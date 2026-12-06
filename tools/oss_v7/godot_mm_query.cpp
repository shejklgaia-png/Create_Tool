// Offline search only. Uses pinned upstream KDTree and minimal packed-array ABI-free shim.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <iomanip>
#include <limits>
#include <stdexcept>
#include <vector>
#include "kd_tree.h"
int main(){
  try{
    int n,d,q;
    if(!(std::cin>>n>>d>>q)||n<1||n>100000||d<1||d>128||q<1||q>10000||1LL*n*d*q>100000000)throw std::runtime_error("Invalid dimensions");
    auto scalar=[](){float x;if(!(std::cin>>x)||!std::isfinite(x)||std::abs(x)>10000)throw std::runtime_error("Invalid feature");return x;};
    std::vector<float> data(n*d),weights(d),query(d);
    for(auto &x:weights){x=scalar();if(x<0)throw std::runtime_error("Negative weight");}
    if(std::none_of(weights.begin(),weights.end(),[](float w){return w>0;}))throw std::runtime_error("All-zero weights");
    for(auto &x:data)x=scalar();
    KDTree tree(data.data(),d,n);
    auto serialized=tree.get_node_indices();KDTree rebuilt(d);rebuilt.rebuild_tree(n,serialized);
    float max_delta=0;
    std::cout<<std::setprecision(9)<<"{\"queries\":[";
    for(int k=0;k<q;k++){
      for(auto &x:query)x=scalar();
      auto cost=[&](int i){float c=0;for(int j=0;j<d;j++){float x=data[i*d+j]-query[j];c+=x*x*weights[j];}return c;};
      int found=tree.search_nn(data.data(),query.data(),weights), restored=rebuilt.search_nn(data.data(),query.data(),weights);
      int exact=0;for(int i=1;i<n;i++)if(cost(i)<cost(exact))exact=i;
      if(found<0||found>=n||restored<0||restored>=n)throw std::runtime_error("Invalid index");
      float best=cost(exact),delta=std::max(std::abs(cost(found)-best),std::abs(cost(restored)-best));
      if(delta>1e-5f*std::max(1.f,best))throw std::runtime_error("Search differs from exhaustive cost");
      max_delta=std::max(max_delta,delta);
      if(k)std::cout<<",";
      std::cout<<"{\"frame\":"<<found<<",\"rebuilt_frame\":"<<restored<<",\"exhaustive_frame\":"<<exact<<",\"cost\":"<<cost(found)<<"}";
    }
    std::string extra;if(std::cin>>extra)throw std::runtime_error("Trailing input");
    std::cout<<"],\"frames\":"<<n<<",\"dimensions\":"<<d<<",\"max_cost_delta\":"<<max_delta<<",\"quality_approved\":false,\"scope\":\"offline upstream KDTree only; not GDExtension\"}\n";
  }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
