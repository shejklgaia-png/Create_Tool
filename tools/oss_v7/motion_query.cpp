// Offline production query adapter for the pinned upstream MIT search code.
// No downloaded animation dataset, no game runtime integration.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cfloat>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <vector>
#include "common.h"
#include "vec.h"
#include "quat.h"
#include "array.h"
#include "character.h"
#include "database.h"
#include "spring.h"
int main(){
    try{
        int n,d,rs,current,end,around;
        float transition;
        if(!(std::cin>>n>>d>>rs>>current>>transition>>end>>around)||
           n<1||n>100000||d<1||d>128||rs<1||rs>n||current<-1||current>=n||
           !std::isfinite(transition)||transition<0||transition>1e6f||end<0||around<0)
            throw std::runtime_error("Invalid dimensions/options");
        database db;
        db.bone_positions.resize(n,1);
        db.features.resize(n,d);
        db.features_offset.resize(d);
        db.features_scale.resize(d);
        db.range_starts.resize(rs);db.range_stops.resize(rs);
        int prev=0;
        for(int r=0;r<rs;r++){
            int a,b;if(!(std::cin>>a>>b)||a!=prev||b<=a||b>n||b-a<=end)
                throw std::runtime_error("Invalid clip ranges");
            db.range_starts(r)=a;db.range_stops(r)=b;prev=b;
        }
        if(prev!=n)throw std::runtime_error("Ranges must partition all frames");
        auto scalar=[](){float v;if(!(std::cin>>v)||!std::isfinite(v)||std::abs(v)>1e6f)throw std::runtime_error("Invalid weighted feature");return v;};
        // Caller must use same standardized/weighted features and query.
        for(int j=0;j<d;j++){db.features_offset(j)=0;db.features_scale(j)=1;}
        for(int i=0;i<n;i++)for(int j=0;j<d;j++)db.features(i,j)=scalar();
        array1d<float> query(d);for(int j=0;j<d;j++)query(j)=scalar();
        std::string extra;if(std::cin>>extra)throw std::runtime_error("Trailing input");
        database_build_bounds(db);
        int best=current;float cost=FLT_MAX;
        database_search(best,cost,db,query,transition,end,around);
        if(best<0||!std::isfinite(cost))throw std::runtime_error("No eligible candidate");
        // Independent exhaustive oracle (also checks the accelerated search result).
        int exact=current;float exactCost=FLT_MAX;
        auto distance=[&](int i){float c=0;for(int j=0;j<d;j++){float x=query(j)-db.features(i,j);c+=x*x;}return c;};
        if(current>=0)exactCost=distance(current);
        for(int r=0;r<rs;r++)for(int i=db.range_starts(r);i<db.range_stops(r)-end;i++){
            if(current>=0&&std::abs(i-current)<around)continue;
            float c=distance(i)+transition;
            if(c<exactCost){exactCost=c;exact=i;}
        }
        if(std::abs(cost-exactCost)>1e-4f*std::max(1.0f,exactCost))
            throw std::runtime_error("Accelerated search differs from exhaustive result");
        float x=0,v=0;for(int i=0;i<60;i++)simple_spring_damper_exact(x,v,1.0f,0.15f,1.0f/60);
        std::cout<<std::setprecision(9)<<"{\"selected_frame\":"<<best<<",\"weighted_cost\":"<<cost
            <<",\"exhaustive_frame\":"<<exact<<",\"exhaustive_cost\":"<<exactCost
            <<",\"spring_after_60_frames\":"<<x<<",\"quality_approved\":false}\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
