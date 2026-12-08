#include "queen_model.hpp"

#include <iostream>
#include <tuple>
#include <cstdint>
#include <unordered_set>

struct BeamNode {
    std::string state;
    int parent,gap,blockers,score;
    uint64_t tie;
    Move move;
};

uint64_t mixed(uint64_t value) {
    value=(value^(value>>30))*0xbf58476d1ce4e5b9ULL;
    value=(value^(value>>27))*0x94d049bb133111ebULL;
    return value^(value>>31);
}

std::vector<Move> search_witness(const std::string& a,const std::string& b,int limit,
                                 size_t width,int weight,uint64_t seed,const std::vector<int>& surcharge) {
    Board source(a),goal(b);
    Target target(b);
    int n=goal.n;
    std::vector<int> penalties(n*n);
    for (int r=0;r<n;++r) for (int c=0;c<n;++c)
        if (goal.col[r]!=c)
            penalties[r*n+c]=surcharge[r*n+c]+(goal.col[r]>=0)+(goal.row[c]>=0)
                             +(goal.down[r-c+n-1]>=0)+(goal.up[r+c]>=0);
    int total=0;
    for (int r=0;r<n;++r) if (source.col[r]>=0) total+=penalties[r*n+source.col[r]];
    std::vector<BeamNode> tree{{a,-1,target.gap(source),total,0,0,{}}};
    std::unordered_set<std::string> settled{a};
    size_t left=0,right=1;
    for (int d=1;left<right && d<=limit;++d) {
        std::vector<BeamNode> next;
        std::unordered_set<std::string> seen;
        for (size_t i=left;i<right;++i) {
            const auto& record=tree[i];
            Board current(record.state);
            for (auto m:current.moves()) {
                int gap=target.after(record.gap,m);
                if (gap>limit-d) continue;
                if (!gap) {
                    std::vector<Move> path{m};
                    for (int p=int(i);tree[p].parent>=0;p=tree[p].parent) path.push_back(tree[p].move);
                    std::reverse(path.begin(),path.end());
                    return path;
                }
                current.apply(m);
                if (!settled.count(current.key) && seen.insert(current.key).second) {
                    int blocks=record.blockers-penalties[m.r*n+m.c]+penalties[m.s*n+m.t];
                    uint64_t tie=mixed(std::hash<std::string>{}(current.key)+seed*1009);
                    next.push_back({current.key,int(i),gap,blocks,gap*weight+blocks,tie,m});
                }
                current.undo(m);
            }
        }
        auto better=[](const BeamNode& a,const BeamNode& b) {
            return std::tie(a.score,a.tie,a.state)<std::tie(b.score,b.tie,b.state);
        };
        if (next.size()>width) {
            std::nth_element(next.begin(),next.begin()+width,next.end(),better);
            next.resize(width);
        }
        left=tree.size();
        for (auto& entry:next) {
            settled.insert(entry.state);
            tree.push_back(std::move(entry));
        }
        right=tree.size();
    }
    return {};
}

int main(int argc,char** argv) {
    if (argc!=4 && argc!=5) return 2;
    int n,upper;
    std::cin>>n>>upper;
    if (n<2 || n>254 || upper<0) return 2;
    std::string a(n,' '),b(n,' ');
    for (auto* state:{&a,&b})
        for (char& c:*state) {
            int value;
            if (!(std::cin>>value) || value<0 || value>n) return 2;
            c=char(value);
        }
    std::vector<int> surcharge(n*n,argc==5?std::stoi(argv[4]):0);
    if(argc==5){int count;if(!(std::cin>>count)||count<0||count>n*n)return 2;
        for(int i=0;i<count;++i){int v;if(!(std::cin>>v)||v<1||v>n*n)return 2;surcharge[v-1]=0;}}
    auto path=search_witness(a,b,upper-1,std::stoul(argv[1]),std::stoi(argv[2]),std::stoull(argv[3]),surcharge);
    std::cout<<path.size()<<'\n';
    for (Move m:path) std::cout<<1+m.r*n+m.c<<' '<<1+m.s*n+m.t<<'\n';
    return 0;
}
