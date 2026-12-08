#pragma once

#include <algorithm>
#include <cstdlib>
#include <cstdint>
#include <iterator>
#include <string>
#include <utility>
#include <vector>

struct Move { int r,c,s,t; };
struct Summary { int missing, cycles, detached, terminal, best_drop, reverse_rook, reverse_drop; };

class Board {
public:
    int n, row_hole=0, col_hole=0;
    std::vector<int> col, row, down, up;
    std::string key;

    explicit Board(const std::string& state)
        : n(int(state.size())), col(n,-1), row(n,-1), down(2*n-1,-1), up(2*n-1,-1), key(state) {
        for (int r=0;r<n;++r) {
            int c=static_cast<unsigned char>(state[r]);
            if (c==n) row_hole=r;
            else put(r,c);
        }
        col_hole=int(std::find(row.begin(),row.end(),-1)-row.begin());
    }

    void put(int r,int c) {
        col[r]=c; row[c]=r; down[r-c+n-1]=r; up[r+c]=r;
        key[r]=char(c);
    }
    void remove(int r,int c) {
        col[r]=-1; row[c]=-1; down[r-c+n-1]=-1; up[r+c]=-1;
        key[r]=char(n);
    }
    void apply(Move m) {
        int old_r=row_hole,old_c=col_hole;
        remove(m.r,m.c);
        put(m.s,m.t);
        if (m.s==old_r) row_hole=m.r;
        if (m.t==old_c) col_hole=m.c;
    }
    void undo(Move m) { apply({m.s,m.t,m.r,m.c}); }

    std::vector<Move> moves() const {
        std::vector<Move> result;
        result.reserve(3*n);
        for (int r=0;r<n;++r) {
            int c=col[r];
            if (c<0) continue;
            for (auto [s,t]: {std::pair{r,col_hole},std::pair{row_hole,c},std::pair{row_hole,col_hole}}) {
                int a=down[s-t+n-1],b=up[s+t];
                if ((a<0 || a==r) && (b<0 || b==r)) result.push_back({r,c,s,t});
            }
        }
        return result;
    }
};

class Target {
    Board goal;
    std::vector<int> goal_inverse, blocked_at_goal;
public:
    explicit Target(const std::string& key) : goal(key),goal_inverse(goal.row),blocked_at_goal(goal.n*goal.n) {
        goal_inverse[goal.col_hole]=goal.row_hole;
        for (int r=0;r<goal.n;++r)
            for (int c=0;c<goal.n;++c)
                if (goal.col[r]!=c)
                    blocked_at_goal[r*goal.n+c]=(goal.col[r]>=0)+(goal.row[c]>=0)
                        +(goal.down[r-c+goal.n-1]>=0)+(goal.up[r+c]>=0);
    }

    Summary summary(const Board& b, int missing) const {
        bool seen[255]{};
        int swaps=0,detached=0, reverse_detached=0;
        bool same_cycle=false;
        for (int r=0;r<b.n;++r) {
            if (seen[r]) continue;
            int at=r,size=0;
            bool active=false, active_in_reverse=false;
            while (!seen[at]) {
                active |= at==b.row_hole;
                active_in_reverse |= at==goal.row_hole;
                seen[at]=true;
                ++size;
                int c=b.col[at];
                at=goal_inverse[c<0?b.col_hole:c];
            }
            same_cycle |= active && active_in_reverse;
            swaps+=size-1;
            detached += size>1 && !active;
            reverse_detached += size>1 && !active_in_reverse;
        }
        int th=goal.row_hole;
        int terminal=(b.row_hole!=th && b.col[th]==goal.col_hole)
                    || (same_cycle && detached>0);
        int smallest=5;
        for (int r=0;r<b.n && smallest>1;++r) {
            int c=goal.col[r];
            if (c<0 || b.col[r]==c) continue;
            int blockers[4]={b.col[r]<0?-1:r,b.row[c],b.down[r-c+b.n-1],b.up[r+c]};
            int total=0;
            for (int j=0;j<4;++j)
                if (blockers[j]>=0 && std::find(blockers,blockers+j,blockers[j])==blockers+j) ++total;
            smallest=std::min(smallest,total);
        }
        int reverse_terminal=(b.row_hole!=th && goal.col[b.row_hole]==b.col_hole)
                            || (same_cycle && reverse_detached>0);
        int reverse_minimum=5;
        for (int r=0;r<b.n && reverse_minimum>1;++r) {
            int c=b.col[r];
            if (c>=0 && c!=goal.col[r])
                reverse_minimum=std::min(reverse_minimum,blocked_at_goal[r*b.n+c]);
        }
        return {missing,swaps,detached,terminal,std::max(0,smallest-1),
                swaps+reverse_detached+reverse_terminal,std::max(0,reverse_minimum-1)};
    }
    int blockers(const Board& b,int r,int c,int& unique) const {
        int occupied[4]={b.col[r]<0?-1:r,b.row[c],b.down[r-c+b.n-1],b.up[r+c]};
        int count=0;
        unique=-1;
        for (int u:occupied) if (u>=0) { unique=u; ++count; }
        return count;
    }

    bool fits(const Board& b,int gap,int budget) const {
        const int spare=budget-gap;
        if (spare<0) return false;
        if (!gap || spare>=3) return true;
        bool forward=false,reverse=false;
        for (int r=0;r<b.n && !(forward && reverse);++r) {
            if (b.col[r]==goal.col[r]) continue;
            if (goal.col[r]>=0 && !forward) {
                int first;
                forward=blockers(b,r,goal.col[r],first)<=spare+1;
            }
            if (b.col[r]>=0)
                reverse |= blocked_at_goal[r*b.n+b.col[r]]<=spare+1;
        }
        if (!forward || !reverse) return false;
        if (spare>0) return true;
        auto h=summary(b,gap);
        return h.cycles+h.detached+h.terminal<=budget;
    }

    // Exact zero-slack suffix, with a fallback when the small local branching
    // budget is exhausted. Edges are only between disappearing and arriving queens.
    int monotone(const Board& b,int gap,std::vector<Move>& output) const {
        if (gap>64) return -1;
        using Mask=std::uint64_t;
        using Cell=std::pair<int,int>;
        std::vector<Cell> source,target;
        for (int r=0;r<b.n;++r) {
            if (b.col[r]==goal.col[r]) continue;
            if (b.col[r]>=0) source.emplace_back(r,b.col[r]);
            if (goal.col[r]>=0) target.emplace_back(r,goal.col[r]);
        }
        std::vector<Mask> dependency(gap,0), reverse(gap,0);
        int source_index[255];
        std::fill(std::begin(source_index),std::end(source_index),-1);
        for (int i=0;i<gap;++i) source_index[source[i].first]=i;
        for (int j=0;j<gap;++j) {
            auto [r,c]=target[j];
            int blockers[4]={b.col[r]<0?-1:r,b.row[c],b.down[r-c+b.n-1],b.up[r+c]};
            for (int u:blockers) if (u>=0) {
                int i=source_index[u];
                if (i>=0) {
                    dependency[j] |= Mask{1}<<i;
                    reverse[i] |= Mask{1}<<j;
                }
            }
        }
        Mask full=gap==64?~Mask{0}:(Mask{1}<<gap)-1;
        int budget=400;
        auto move=[&](int i,int j) {
            return Move{source[i].first,source[i].second,target[j].first,target[j].second};
        };
        auto walk=[&](auto&& self,Mask left,Mask right)->int {
            if (!left) return 1;
            if (--budget<0) return -1;
            int free_goal=-1;
            for (Mask tasks=right;tasks;tasks &= tasks-1) {
                int j=__builtin_ctzll(tasks);
                Mask blockers=dependency[j]&left;
                if (!blockers) free_goal=j;
                else if (!(blockers&(blockers-1))) {
                    int i=__builtin_ctzll(blockers);
                    output.push_back(move(i,j));
                    int answer=self(self,left^blockers,right^(Mask{1}<<j));
                    if (answer!=1) output.pop_back();
                    return answer;
                }
            }
            if (free_goal<0) return 0;
            bool free_source=false;
            for (Mask pieces=left;pieces;pieces &= pieces-1) {
                int i=__builtin_ctzll(pieces);
                Mask affected=reverse[i]&right;
                if (!affected) free_source=true;
                else if (!(affected&(affected-1))) {
                    int j=__builtin_ctzll(affected);
                    int answer=self(self,left^(Mask{1}<<i),right^affected);
                    if (answer==1) output.push_back(move(i,j));
                    return answer;
                }
            }
            if (!free_source) return 0;
            for (Mask pieces=left;pieces;pieces &= pieces-1) {
                int i=__builtin_ctzll(pieces);
                output.push_back(move(i,free_goal));
                int answer=self(self,left^(Mask{1}<<i),right^(Mask{1}<<free_goal));
                if (answer==1) return 1;
                output.pop_back();
                if (answer<0) return -1;
            }
            return 0;
        };
        return walk(walk,full,full);
    }

    std::vector<Move> progress_moves(const Board& b) const {
        std::vector<Move> result;
        for (int r=0;r<b.n;++r) {
            int c=goal.col[r];
            if (c<0 || c==b.col[r]) continue;
            int who;
            int count=blockers(b,r,c,who);
            if (!count) {
                for (int u=0;u<b.n;++u)
                    if (b.col[u]>=0 && b.col[u]!=goal.col[u])
                        result.push_back({u,b.col[u],r,c});
            } else if (count==1 && b.col[who]!=goal.col[who]) {
                result.push_back({who,b.col[who],r,c});
            }
        }
        return result;
    }

    int gap(const Board& b) const {
        int d=0;
        for (int r=0;r<b.n;++r) d+=goal.col[r]>=0 && goal.col[r]!=b.col[r];
        return d;
    }
    int after(int gap, Move m) const {
        return gap + (goal.col[m.r]==m.c) - (goal.col[m.s]==m.t);
    }
};

