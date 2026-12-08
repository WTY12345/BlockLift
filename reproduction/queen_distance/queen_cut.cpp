// Decide length <= limit by covering a reverse reduced-cost ball and testing
// a forward cut. Filter absence is conclusive; positives trigger exact search.
#include "queen_model.hpp"
#include <array>
#include <atomic>
#include <chrono>
#include <cstring>
#include <iostream>
#include <memory>
#include <thread>

using Clock=std::chrono::steady_clock;
uint64_t mix(uint64_t x) {
    x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
struct Cache {
    int n; size_t slots;
    std::vector<uint64_t> hashes;
    std::vector<int16_t> depths;
    std::vector<int16_t> priority;
    bool tiered=false;
    std::vector<char> keys;
    Cache(int side,int power):n(side),slots(size_t(1)<<power),hashes(slots),depths(slots,-1),priority(slots,32767),keys(slots*n){}
    bool covered(uint64_t h,const std::string& k,int depth,int cost) {
        size_t pos=h&(slots-1);
        if(tiered){
            size_t first=pos&~size_t(3),worst=first+1;
            bool matched=false;
            for(size_t i=first;i<first+4;++i){
                if(depths[i]>=0 && hashes[i]==h && std::memcmp(keys.data()+i*n,k.data(),n)==0){
                    if(depths[i]<=depth)return true;
                    pos=i;matched=true;break;
                }
                if(i>first && priority[i]>priority[worst])worst=i;
            }
            if(!matched)pos=cost<=priority[worst]?worst:first;
            priority[pos]=int16_t(cost);
            hashes[pos]=h;depths[pos]=int16_t(depth);std::memcpy(keys.data()+pos*n,k.data(),n);
            return false;
        }
        char* stored=keys.data()+pos*n;
        if(depths[pos]>=0 && hashes[pos]==h && std::memcmp(stored,k.data(),n)==0) {
            if(depths[pos]<=depth) return true;
        } else if(depths[pos]>=0 && depths[pos]+2<depth && ((h>>32)&7)!=0) {
            // Skipping insertion cannot skip a search branch.
            return false;
        }
        hashes[pos]=h; depths[pos]=depth;std::memcpy(stored,k.data(),n);
        return false;
    }
    void clear(){std::fill(depths.begin(),depths.end(),-1);std::fill(priority.begin(),priority.end(),32767);}
};
struct Filter {
    std::vector<uint64_t> words; size_t mask;
    explicit Filter(int power):words(size_t(1)<<(power-6)),mask(words.size()*64-1){}
    bool test(uint64_t h,bool insert) {
        uint64_t step=mix(h+17)|1;
        for(int i=0;i<6;++i,h+=step) {
            size_t bit=h&mask;
            uint64_t flag=uint64_t(1)<<(bit&63);
            auto& w=words[bit>>6];
            if(insert) w|=flag;
            else if(!(w&flag)) return false;
        }
        return true;
    }
};
struct Decision {
    Board b;
    std::array<Target,2> target;
    std::array<std::string,2> roots;
    std::array<int,255> source_row{};
    std::vector<uint64_t> salts;
    std::array<uint64_t,12> down{}, up{}, mirror{};
    Cache cache;
    std::shared_ptr<std::vector<Filter>> covers;
    int limit,split,base, reverse_budget;
    std::array<uint64_t,3> visits{}, hits{};
    Clock::time_point deadline;
    bool stopped=false;
    bool commute=false;
    int threads=1,shard=0,shards=1,shard_depth=1,cache_power=0,filter_power=0;
    std::atomic<bool>* finished=nullptr;
    std::vector<Move> stack, answer;
    Decision(const std::string& s,const std::string& t,int length,int cut,double seconds,int memory,int bits,
             std::shared_ptr<std::vector<Filter>> shared=nullptr):
        b(t),target{Target(s),Target(t)},roots{s,t},salts(s.size()*s.size()),cache(int(s.size()),memory),
        covers(shared?shared:std::make_shared<std::vector<Filter>>()),
        limit(length),split(cut),base(target[0].gap(b)),reverse_budget(2*(limit-base)-cut),
        deadline(seconds>0?Clock::now()+std::chrono::duration_cast<Clock::duration>(
                     std::chrono::duration<double>(seconds)):Clock::time_point::max()) {
        for(size_t i=0;i<salts.size();++i) salts[i]=mix(i+0x9e3779b97f4a7c15ULL);
        cache_power=memory;filter_power=bits;
        if(!shared)for(int k=0;k<=reverse_budget;++k)covers->emplace_back(std::max(6,bits-(reverse_budget-k)));
        source_row.fill(-1);
        for(int r=0;r<b.n;++r) if(uint8_t(s[r])<b.n) source_row[uint8_t(s[r])]=r;
        reset_diagonals();
    }
    void toggle(int r,int c) {
        auto flip=[](auto& bits,int i){bits[i/64]^=uint64_t(1)<<(i%64);};
        flip(down,r-c+b.n-1);flip(mirror,c-r+b.n-1);flip(up,r+c);
    }
    void reset_diagonals(){
        down.fill(~uint64_t(0));mirror.fill(~uint64_t(0));up.fill(~uint64_t(0));
        for(int r=0;r<b.n;++r)if(b.col[r]>=0)toggle(r,b.col[r]);
    }
    static uint64_t slice(const std::array<uint64_t,12>& a,int i) {
        unsigned shift=i%64;
        return (a[i/64]>>shift) | (shift ? a[i/64+1]<<(64-shift) : 0);
    }
    uint64_t hash() const {
        uint64_t h=0;
        for(int r=0;r<b.n;++r) if(b.col[r]>=0) h^=salts[r*b.n+b.col[r]];
        return h;
    }
    bool possible(uint64_t h,int forward_cost) {
        int allowed=2*(limit-base)-forward_cost;
        return allowed>=0 && (*covers)[std::min(reverse_budget,allowed)].test(h,false);
    }
    uint64_t action_order(Move m)const{
        int axis_key,coordinate;
        if(m.r==m.s){coordinate=m.r;axis_key=2*(coordinate/64);}
        else if(m.c==m.t){coordinate=m.c;axis_key=2*(coordinate/64)+1;}
        else{coordinate=m.r;axis_key=8;}
        return (uint64_t(axis_key*256+coordinate)<<32) |
               (uint64_t(m.r*b.n+m.c)<<16) | uint64_t(m.s*b.n+m.t);
    }
    static bool attack(int r,int c,int s,int t){
        return r==s || c==t || std::abs(r-s)==std::abs(c-t);
    }
    bool canonical(Move m)const{
        uint64_t order=action_order(m);
        for(auto it=stack.rbegin();it!=stack.rend();++it){
            Move p=*it;
            // Bubble the new jump left across the independent suffix. If the
            // first dependency shares a vacated/filled cell, two jumps collapse.
            if((p.r==m.s&&p.c==m.t)||(p.s==m.r&&p.t==m.c))return false;
            if((p.r==m.r&&p.c==m.c)||(p.s==m.s&&p.t==m.t) ||
               attack(p.r,p.c,m.s,m.t)||attack(p.s,p.t,m.r,m.c)) break;
            if(order<action_order(p))return false;
        }
        return true;
    }
    static bool three_step_chord(Move p,Move q,Move m){
        bool fill_first=(p.r==m.s && p.c==m.t), move_first=(p.s==m.r && p.t==m.c);
        if(!fill_first && !move_first)return false;
        if(fill_first && move_first)return true;
        // Two unmatched old cells and two unmatched new cells remain. The
        // geodesic has length two unless their attack graph is K(2,2).
        int r=fill_first?m.r:p.r,c=fill_first?m.c:p.c;
        int s=fill_first?p.s:m.s,t=fill_first?p.t:m.t;
        return !(attack(r,c,s,t)&&attack(r,c,q.s,q.t)&&attack(q.r,q.c,s,t)&&attack(q.r,q.c,q.s,q.t));
    }
    // mode 0 builds reverse cover; 1 traverses forward cut; 2 validates
    // candidate suffix with all legal moves and an admissible difference bound.
    bool walk(int mode,int g,int gs,int gt,uint64_t h) {
        if((++visits[mode]&16383)==0 && (Clock::now()>=deadline || (finished&&finished->load(std::memory_order_relaxed)))) {stopped=true;return false;}
        int remaining=limit-g;
        if(mode && !gt){answer=stack;return true;}
        if(!mode && !gs){
            answer.clear();for(auto it=stack.rbegin();it!=stack.rend();++it)
                answer.push_back({it->s,it->t,it->r,it->c});
            return true;
        }
        int k=2*g+(mode?gt-gs:gs-gt)-base;
        if(mode==1 && k>=split) {
            if(!possible(h,k))return false;
            ++hits[1]; return walk(2,g,gs,gt,h);
        }
        if(cache.covered(h,b.key,g,k))return false;
        if(!mode) for(int cap=k;cap<=reverse_budget;++cap)(*covers)[cap].test(h,true);
        if((mode?gt:gs)>remaining || !remaining)return false;
        if(mode==2 && !target[1].fits(b,gt,remaining))return false;
        // At zero spare, the exact monotone solver may decide the suffix.
        if(mode==2 && remaining==gt) {
            int ans=target[1].monotone(b,gt,stack);
            if(ans==1){answer=stack;return true;}
            if(ans==0)return false;
        }
        const int rowhole=b.row_hole,colhole=b.col_hole,n=b.n;
        auto consider=[&](int r,int c,int s,int t) {
            Move m{r,c,s,t};
            if(mode==1 && shards>1 && g==shard_depth-1){
                uint64_t prefix=action_order(m);
                if(shard_depth==2)prefix^=mix(action_order(stack.front())+31);
                if(int(mix(prefix)%shards)!=shard)return false;
            }
            if(!stack.empty()) {
                auto p=stack.back();
                // Either repeated square makes the two jumps a single jump
                // (or a return to the initial state).
                if((p.r==s && p.c==t) || (p.s==r && p.t==c))return false;
            }
            int ns=target[0].after(gs,m),nt=target[1].after(gt,m);
            if((mode?nt:ns)>remaining-1)return false;
            if(!mode && 2*(g+1)+ns-nt-base>reverse_budget)return false;
            if(commute && stack.size()>=2 && three_step_chord(stack[stack.size()-2],stack.back(),m))return false;
            if(commute && !canonical(m))return false;
            uint64_t nh=h^salts[r*n+c]^salts[s*n+t];
            if(mode && nt && 2*(g+1)+nt-ns-base>=split && !possible(nh,2*(g+1)+nt-ns-base))return false;
            toggle(r,c);toggle(s,t);
            b.apply(m);stack.push_back(m);
            bool ok=walk(mode,g+1,ns,nt,nh);
            stack.pop_back();b.undo(m);toggle(s,t);toggle(r,c);return ok;
        };
        int d=b.down[rowhole-colhole+n-1],u=b.up[rowhole+colhole];
        // A horizontal or vertical move cannot keep the moving queen's
        // diagonal. Both destination diagonals must therefore be vacant.
        const bool exact_cost_only = !commute && !mode && k==reverse_budget;
        if(exact_cost_only) {
            const auto& destination=roots[0];
            int c=uint8_t(destination[rowhole]);
            if(c<n && c!=colhole && b.down[rowhole-c+n-1]<0 && b.up[rowhole+c]<0) {
                if(consider(b.row[c],c,rowhole,c)||stopped)return !stopped;
            }
            int r=source_row[colhole];
            if(r>=0 && r!=rowhole && b.down[r-colhole+n-1]<0 && b.up[r+colhole]<0) {
                if(consider(r,b.col[r],r,colhole)||stopped)return !stopped;
            }
            if(c!=colhole)return false;
        } else {
            for(int off=0;off<n;off+=64){
                uint64_t hmask=slice(down,n-1-colhole+off)&slice(up,colhole+off);
                uint64_t vmask=slice(mirror,n-1-rowhole+off)&slice(up,rowhole+off);
                if(n-off<64){uint64_t valid=(uint64_t(1)<<(n-off))-1;hmask&=valid;vmask&=valid;}
                while(hmask){int r=off+__builtin_ctzll(hmask);hmask&=hmask-1;
                    if(r!=rowhole && (consider(r,b.col[r],r,colhole)||stopped))return !stopped;}
                while(vmask){int c=off+__builtin_ctzll(vmask);vmask&=vmask-1;
                    if(c!=colhole && (consider(b.row[c],c,rowhole,c)||stopped))return !stopped;}
            }
        }
        if(!stack.empty() && stack.back().r==rowhole && stack.back().c==colhole)return false;
        if(d>=0 || u>=0){
            if(d>=0 && u>=0 && d!=u)return false;
            int r=std::max(d,u);
            if(consider(r,b.col[r],rowhole,colhole)||stopped)return !stopped;
        }else{
            for(int r=0;r<n;++r) if(r!=rowhole && (consider(r,b.col[r],rowhole,colhole)||stopped))return !stopped;
        }
        return false;
    }
    int run() {
        if(limit<base)return 0;
        if(split<0 || reverse_budget<0)throw std::invalid_argument("split outside interval");
        if(walk(0,0,base,0,hash()))return 1;
        if(stopped)return -1;
        if(threads>1 && split>0){
            const bool use_tiers=cache.tiered;
            cache=Cache(b.n,2);
            std::atomic<bool> found{false};
            std::vector<std::unique_ptr<Decision>> workers;
            std::vector<std::thread> jobs;
            for(int i=0;i<threads;++i){
                int power=cache_power-(threads>2?2:1);
                auto p=std::make_unique<Decision>(roots[0],roots[1],limit,split,1.0,std::max(power,10),filter_power,covers);
                p->deadline=deadline;p->finished=&found;p->commute=commute;p->cache.tiered=use_tiers;
                p->shard=i;p->shards=threads;p->shard_depth=shard_depth;p->b=Board(roots[0]);p->reset_diagonals();
                workers.push_back(std::move(p));
            }
            for(auto& ptr:workers){Decision* worker=ptr.get();
                jobs.emplace_back([worker,&found]{
                    if(worker->walk(1,0,0,worker->base,worker->hash()))found.store(true,std::memory_order_relaxed);
                });
            }
            for(auto& job:jobs)job.join();
            for(auto& p:workers){
                visits[1]+=p->visits[1];visits[2]+=p->visits[2];hits[1]+=p->hits[1];
                stopped|=p->stopped;if(!p->answer.empty())answer=std::move(p->answer);
            }
            if(found)return 1;
            return stopped?-1:0;
        }
        cache.clear();b=Board(roots[0]);reset_diagonals();
        if(walk(1,0,0,base,hash()))return 1;
        return stopped?-1:0;
    }
};
int main(int argc,char** argv) {
    if(argc<5 || argc>10)return 2;
    int n,limit;if(!(std::cin>>n>>limit)||n<2||n>254||limit<0||limit>2000)return 2;
    std::array<std::string,2> root{std::string(n,0),std::string(n,0)};
    for(auto& k:root)for(char& c:k){int x;if(!(std::cin>>x)||x<0||x>n)return 2;c=char(x);}
    Decision d(root[0],root[1],limit,std::stoi(argv[1]),std::stod(argv[2]),std::stoi(argv[3]),std::stoi(argv[4]));
    for(int j=5;j<argc;++j){
        if(std::string(argv[j])=="--commute")d.commute=true;
        else if(std::string(argv[j])=="--tiered")d.cache.tiered=true;
        else if(std::string(argv[j])=="--second-edge")d.shard_depth=2;
        else if(std::string(argv[j])=="--threads" && j+1<argc){d.threads=std::stoi(argv[++j]);if(d.threads<1||d.threads>16)return 2;}
        else return 2;
    }
    int result=d.run();std::cout<<result<<' '<<d.visits[0]<<' '<<d.visits[1]<<' '<<d.visits[2]<<' '<<d.hits[1]<<'\n';
    for(Move m:d.answer)std::cout<<1+m.r*n+m.c<<' '<<1+m.s*n+m.t<<'\n';
}
