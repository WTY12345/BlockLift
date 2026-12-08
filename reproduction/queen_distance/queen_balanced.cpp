// Bidirectional Dijkstra with the balanced endpoint-difference potential.
#include "queen_model.hpp"
#include <array>
#include <chrono>
#include <deque>
#include <iostream>
#include <limits>
#include <stdexcept>

using Index = uint32_t;
constexpr Index none = std::numeric_limits<Index>::max();
struct Entry {
    uint64_t hash;
    Index parent, next;
    uint16_t from, to, depth;
    bool settled;
};

uint64_t salt(int square) {
    uint64_t x = uint64_t(square) + 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct Side {
    std::string root;
    int n, head = 0;
    std::deque<Entry> nodes;
    std::vector<Index> buckets;
    std::vector<std::deque<Index>> queue;
    Side(const std::string& state, size_t limit, int upper) :
        root(state), n(int(state.size())), buckets(1,none), queue(2*upper+3) {
        while (buckets.size() < limit/2) buckets.resize(2*buckets.size(),none);
        uint64_t hash=0;
        for (int r=0;r<n;++r)
            if (uint8_t(root[r])!=n) hash ^= salt(r*n+uint8_t(root[r]));
        insert(hash,none,0,0,0,0);
    }
    std::string unpack(Index id) const {
        std::string key=root;
        // Read the most recent edit of each row directly in reverse order.
        bool known[255]{};
        for (; nodes[id].parent!=none;id=nodes[id].parent) {
            const Entry& e=nodes[id];
            int s=e.to/n,r=e.from/n;
            if (!known[s]) { key[s]=char(e.to%n); known[s]=true; }
            if (!known[r]) { key[r]=char(n); known[r]=true; }
        }
        return key;
    }
    Index find(uint64_t hash,const std::string& key) const {
        for (Index id=buckets[hash&(buckets.size()-1)];id!=none;id=nodes[id].next)
            if (nodes[id].hash==hash && unpack(id)==key) return id;
        return none;
    }
    Index insert(uint64_t hash,Index parent,int from,int to,int g,int k) {
        auto& slot=buckets[hash&(buckets.size()-1)];
        Index id=Index(nodes.size());
        nodes.push_back({hash,parent,slot,uint16_t(from),uint16_t(to),uint16_t(g),false});
        slot=id; queue.at(k).push_back(id); return id;
    }
    int minimum() {
        while (head<int(queue.size())) {
            auto& q=queue[head];
            while (!q.empty() && nodes[q.front()].settled) q.pop_front();
            if (!q.empty()) break;
            ++head;
        }
        return head;
    }
    std::vector<std::pair<int,int>> path(Index id) const {
        std::vector<std::pair<int,int>> moves;
        while (nodes[id].parent!=none) {
            const auto& e=nodes[id];
            moves.emplace_back(1+e.from,1+e.to); id=e.parent;
        }
        std::reverse(moves.begin(),moves.end()); return moves;
    }
};

int main(int argc,char** argv) {
    if (argc!=3 && !(argc==4 && std::string(argv[3])=="--candidate-domain")) return 2;
    const size_t cap=std::stoull(argv[1]);
    const double seconds=std::stod(argv[2]);
    int n,upper; if (!(std::cin>>n>>upper) || n<2 || n>254 || upper<1 || upper>2000) return 2;
    std::array<std::string,2> root{std::string(n,0),std::string(n,0)};
    for (auto& k:root) for(char& c:k) {int x;if(!(std::cin>>x)||x<0||x>n)return 2;c=char(x);}
    std::vector<unsigned char> allowed(n*n,argc==3);
    if(argc==4) {
        int count;if(!(std::cin>>count)||count<0||count>n*n)return 2;
        for(int j=0;j<count;++j){int v;if(!(std::cin>>v)||v<1||v>n*n)return 2;allowed[v-1]=1;}
        for(const auto& state:root)for(int r=0;r<n;++r)
            if(uint8_t(state[r])!=n && !allowed[r*n+uint8_t(state[r])])return 2;
    }
    auto start=std::chrono::steady_clock::now();
    Side a(root[0],cap,upper), b(root[1],cap,upper);
    Target ta(root[0]),tb(root[1]);
    int m=tb.gap(Board(root[0])), lower=m;
    if (!m) { std::cout<<"0 0 0 1 1\n";return 0; }
    size_t expanded=0;
    std::vector<std::pair<int,int>> witness;
    for (;;) {
        int ka=a.minimum(), kb=b.minimum();
        if (ka==int(a.queue.size()) || kb==int(b.queue.size())) {lower=upper;break;}
        lower=std::min(upper,m+(ka+kb+1)/2);
        if (lower==upper || a.nodes.size()+b.nodes.size()>=cap ||
            std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count()>=seconds) break;
        bool forward=ka<kb || (ka==kb && a.queue[ka].size()<=b.queue[kb].size());
        Side& f=forward?a:b; Side& other=forward?b:a;
        const Target& goal=forward?tb:ta; const Target& origin=forward?ta:tb;
        Index id=f.queue[f.head].front(); f.queue[f.head].pop_front();
        Entry& e=f.nodes[id]; e.settled=true; ++expanded;
        Board board(f.unpack(id)); int gap=goal.gap(board), source_gap=origin.gap(board);
        if (e.depth+gap>=upper) continue;
        for (Move move:board.moves()) {
            if(!allowed[move.s*n+move.t])continue;
            int g=e.depth+1,h=goal.after(gap,move);
            if (g+h>=upper) continue;
            int u=move.r*n+move.c,v=move.s*n+move.t;
            if (e.parent!=none && u==e.to && v==e.from) continue;
            uint64_t hash=e.hash^salt(u)^salt(v);
            board.apply(move);
            Index child=f.find(hash,board.key);
            if (child==none || g<f.nodes[child].depth) {
                int k=2*g+h-origin.after(source_gap,move)-m;
                if (k<f.head) throw std::logic_error("inconsistent potential");
                if (child==none) child=f.insert(hash,id,u,v,g,k);
                else {
                    auto& old=f.nodes[child];
                    if (old.settled) throw std::logic_error("settled improvement");
                    old.parent=id; old.from=u;old.to=v;old.depth=g;
                    f.queue.at(k).push_back(child);
                }
                Index mirror=other.find(hash,board.key);
                if (mirror!=none && g+other.nodes[mirror].depth<upper) {
                    auto first=a.path(forward?child:mirror),last=b.path(forward?mirror:child);
                    for(auto it=last.rbegin();it!=last.rend();++it) first.emplace_back(it->second,it->first);
                    upper=int(first.size()); witness=std::move(first);
                }
            }
            board.undo(move);
        }
    }
    std::cout<<lower<<' '<<upper<<' '<<expanded<<' '<<a.nodes.size()<<' '<<b.nodes.size()<<'\n';
    for(auto [u,v]:witness) std::cout<<u<<' '<<v<<'\n';
}
