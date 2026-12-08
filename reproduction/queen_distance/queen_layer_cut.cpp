// Exact meet on a reduced-cost cut. Each side visits a state at its smallest
// ordinary depth. Hashes select a chain; equality uses the full board.
#include "queen_model.hpp"
#include <array>
#include <chrono>
#include <cstring>
#include <deque>
#include <iostream>

using Clock=std::chrono::steady_clock;
constexpr uint32_t empty_id=UINT32_MAX;
struct Trace {uint64_t hash;uint32_t parent;uint16_t from,to;};
uint64_t salt64(uint64_t x){
    x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL;
    return x^(x>>31);
}
struct LayerSet {
    size_t max_nodes;
    std::string root;
    std::vector<uint32_t> slots;
    std::deque<Trace> trace;
    std::vector<size_t> starts{0};
    int n;
    LayerSet(size_t cap,const std::string& r,uint64_t h):max_nodes(cap),root(r),n(int(r.size())){
        size_t count=1;while(count<cap+cap/3)count*=2;
        slots.resize(count,empty_id);
        add(position(h,r),h,empty_id,0,0);
    }
    std::string board(uint32_t id) const{
        std::string key=root;
        std::array<uint64_t,4> seen{};
        while(trace[id].parent!=empty_id){
            auto e=trace[id];
            int s=e.to/n,r=e.from/n;
            uint64_t t=uint64_t(1)<<(s%64),h=uint64_t(1)<<(r%64);
            if(!(seen[s/64]&t)){key[s]=char(e.to%n);seen[s/64]|=t;}
            if(!(seen[r/64]&h)){key[r]=char(n);seen[r/64]|=h;}
            id=e.parent;
        }
        return key;
    }
    size_t position(uint64_t hash,const std::string& key) const{
        size_t mask=slots.size()-1,pos=hash&mask;
        while(slots[pos]!=empty_id){
            uint32_t id=slots[pos];
            if(trace[id].hash==hash && board(id)==key)break;
            pos=(pos+1)&mask;
        }
        return pos;
    }
    void add(size_t pos,uint64_t hash,uint32_t parent,int u,int v){
        if(slots[pos]!=empty_id)throw std::logic_error("nonempty slot");
        slots[pos]=uint32_t(trace.size());
        trace.push_back({hash,parent,uint16_t(u),uint16_t(v)});
    }
    int depth(uint32_t id)const{return int(std::upper_bound(starts.begin(),starts.end(),id)-starts.begin())-1;}
    std::vector<std::pair<int,int>> path(uint32_t id) const{
        std::vector<std::pair<int,int>> p;
        while(trace[id].parent!=empty_id){
            auto e=trace[id];p.emplace_back(1+e.from,1+e.to);id=e.parent;
        }
        std::reverse(p.begin(),p.end());return p;
    }
};

struct Solver{
    std::array<std::string,2> roots;
    std::array<Target,2> targets;
    std::vector<uint64_t> salts;
    int n,limit,base,split;
    size_t capacity;
    uint64_t visits[2]{},probes=0;
    Clock::time_point end;
    std::vector<std::pair<int,int>> answer;
    Solver(std::string a,std::string b,int l,int cut,size_t cap,double seconds):
        roots{a,b},targets{Target(a),Target(b)},salts(a.size()*a.size()),n(int(a.size())),limit(l),
        base(targets[1].gap(Board(a))),split(cut),capacity(cap),
        end(Clock::now()+std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(seconds))){
        for(size_t i=0;i<salts.size();++i)salts[i]=salt64(i+0x9e3779b97f4a7c15ULL);
    }
    uint64_t hash(const std::string& key){
        uint64_t h=0;for(int r=0;r<n;++r)if(uint8_t(key[r])!=n)h^=salts[r*n+uint8_t(key[r])];return h;
    }
    int cover(bool forward,LayerSet& side,const LayerSet* rev){
        int budget=2*(limit-base)-split;
        for(int g=0;size_t(g)<side.starts.size();++g){
            size_t first=side.starts[g],last=side.trace.size();
            if(first==last)break;
            for(size_t i=first;i<last;++i){
                if(((++visits[forward])&4095)==0 && Clock::now()>=end)return -1;
                Board b(side.board(uint32_t(i)));
                int gs=targets[0].gap(b),gt=targets[1].gap(b);
                auto parent=side.trace[i];
                if(!(forward?gt:gs)){
                    answer=side.path(uint32_t(i));
                    if(!forward){std::reverse(answer.begin(),answer.end());for(auto& p:answer)std::swap(p.first,p.second);}
                    return 1;
                }
                for(Move m:b.moves()){
                    int u=m.r*n+m.c,v=m.s*n+m.t;
                    if(parent.parent!=empty_id && parent.from==v && parent.to==u)continue;
                    int ns=targets[0].after(gs,m),nt=targets[1].after(gt,m);
                    if(g+1+(forward?nt:ns)>limit)continue;
                    int k=2*(g+1)+(forward?nt-ns:ns-nt)-base;
                    if(!forward && k>budget)continue;
                    uint64_t h=parent.hash^salts[u]^salts[v];
                    b.apply(m);
                    if(forward && (!nt || k>=split)){
                        ++probes;
                        size_t pos=rev->position(h,b.key);
                        auto other=rev->slots[pos];
                        if(other!=empty_id && g+1+rev->depth(other)<=limit){
                            answer=side.path(uint32_t(i));answer.emplace_back(u+1,v+1);
                            auto tail=rev->path(other);
                            for(auto it=tail.rbegin();it!=tail.rend();++it)answer.emplace_back(it->second,it->first);
                            return 1;
                        }
                    }else{
                        size_t slot=side.position(h,b.key);
                        if(side.slots[slot]==empty_id){
                            if(side.trace.size()>=side.max_nodes)return -2;
                            side.add(slot,h,uint32_t(i),u,v);
                        }
                    }
                    b.undo(m);
                }
            }
            side.starts.push_back(last);
        }
        return 0;
    }
    int run(size_t& rev_nodes,size_t& fwd_nodes){
        if(limit<base)return 0;
        if(split<0 || split>2*(limit-base))throw std::logic_error("split");
        if(base==0)return 1;
        LayerSet rev(capacity,roots[1],hash(roots[1]));
        int code=cover(false,rev,nullptr);
        rev_nodes=rev.trace.size();if(code)return code;
        LayerSet fwd(capacity,roots[0],hash(roots[0]));
        code=cover(true,fwd,&rev);fwd_nodes=fwd.trace.size();return code;
    }
};
int main(int argc,char** argv){
    if(argc!=4)return 2;
    int n,limit;if(!(std::cin>>n>>limit)||n<2||n>254||limit<0||limit>2000)return 2;
    std::string a(n,0),b(n,0);
    for(auto* k:{&a,&b})for(char& c:*k){int x;if(!(std::cin>>x)||x<0||x>n)return 2;c=char(x);}
    Solver solve(a,b,limit,std::stoi(argv[1]),std::stoull(argv[2]),std::stod(argv[3]));
    size_t rev=0,fwd=0;int code=solve.run(rev,fwd);
    std::cout<<code<<' '<<rev<<' '<<fwd<<' '<<solve.visits[0]<<' '<<solve.visits[1]<<' '<<solve.probes<<'\n';
    for(auto [u,v]:solve.answer)std::cout<<u<<' '<<v<<'\n';
}
