// Independently bound the reduced costs of a prefix and a disjoint suffix.
#include "queen_model.hpp"
#include <chrono>
#include <iostream>
#include <unordered_set>
using Clock=std::chrono::steady_clock;

std::vector<int> near_frequency(const Board& root){
    std::vector<int> seen(root.n*root.n);
    Board b=root;
    for(auto m:root.moves()){
        b.apply(m);
        ++seen[m.s*root.n+m.t]; --seen[m.r*root.n+m.c];
        for(auto x:b.moves()){
            ++seen[x.s*root.n+x.t]; --seen[x.r*root.n+x.c];
            ++seen[m.s*root.n+m.t]; --seen[m.r*root.n+m.c];
        }
        b.undo(m);
    }
    return seen;
}
struct Prefix {
    Board board;
    const std::vector<int>& weight;
    int sign,depth;
    std::vector<std::unordered_set<std::string>> visited;
    size_t expanded=0,cap;
    bool stopped=false;
    Prefix(const std::string& s,const std::vector<int>& w,int dir,int levels,size_t limit):
        board(s),weight(w),sign(dir),depth(levels),visited(levels),cap(limit){}
    bool fits(int g,int budget){
        if(g==depth)return true;
        if(++expanded>cap){stopped=true;return false;}
        // At fixed root, g and board determine the exact spent reduced cost.
        if(!visited[g].insert(board.key).second)return false;
        auto moves=board.moves();
        for(int cost=0;cost<=std::min(4,budget);++cost){
            for(auto m:moves){
                int delta=sign*(weight[m.s*board.n+m.t]-weight[m.r*board.n+m.c]);
                if(2-delta!=cost)continue;
                board.apply(m);
                bool ok=fits(g+1,budget-cost);
                board.undo(m);
                if(ok || stopped)return ok;
            }
        }
        return false;
    }
    int lower(){
        for(int b=0;b<=4*depth;++b){
            for(auto& layer:visited)layer.clear();
            if(fits(0,b) || stopped)return b;
        }
        return 4*depth; // no walk: any finite lower bound is valid
    }
};
int main(int argc,char** argv){
    if(argc!=2)return 2;
    int n,prior;if(!(std::cin>>n>>prior)||n<2||n>254||prior<0)return 2;
    std::string a(n,0),b(n,0);
    for(auto* k:{&a,&b})for(char& c:*k){int x;if(!(std::cin>>x)||x<0||x>n)return 2;c=char(x);}
    Board s(a),t(b);int base=Target(b).gap(s);
    if(prior<base)return 2;
    auto left=near_frequency(s),right=near_frequency(t);
    for(int mode=0;mode<3;++mode){
        std::vector<int> w(n*n,1);
        for(int r=0;r<n;++r)for(int c=0;c<n;++c){
            const int i=r*n+c;
            if(s.col[r]==c && t.col[r]!=c){w[i]=0;continue;}
            if(t.col[r]==c && s.col[r]!=c){w[i]=2;continue;}
            int diff=0;
            if(mode==1)diff=right[i]-left[i];
            if(mode==2){
                auto blockers=[&](const Board& q){
                    return (q.col[r]>=0)+(q.row[c]>=0)+(q.down[r-c+n-1]>=0)+(q.up[r+c]>=0);
                };
                diff=right[i]-left[i];
                if(!diff)diff=blockers(s)-blockers(t);
            }
            w[i]+= (diff>0)-(diff<0);
        }
        Prefix f(a,w,1,prior/2,std::stoull(argv[1])),rev(b,w,-1,prior-prior/2,std::stoull(argv[1]));
        auto began=Clock::now();int l=f.lower(),h=rev.lower();
        int estimate=base+(l+h+1)/2;
        std::cout<<mode<<' '<<base<<' '<<prior<<' '<<l<<' '<<h<<' '<<estimate<<' '
                 <<f.expanded<<' '<<rev.expanded<<' '<<f.stopped<<' '<<rev.stopped<<' '
                 <<std::chrono::duration<double>(Clock::now()-began).count()<<'\n';
    }
}
