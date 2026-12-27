#include <math.h>
/* P: 点(骨の座標) ks: 点の倍率 Rp,tp / Rs,ts: コマごとの向き(列ごと)と位置 F: 深さの格子 k: 格子の倍率 -> コマごとの一番深い所と、深さ20mm超の点の割合 */
void run(const float*P,int n,float ks,const float*Rp,const float*tp,const float*Rs,const float*ts,int nf,const float*F,const int*d,const float*lo,float st,float k,float*out,float*frac,int*idx){
 float c[3]={0,0,0},r=0;for(int i=0;i<n;i++)for(int a=0;a<3;a++)c[a]+=P[3*i+a]/n;for(int i=0;i<n;i++){float e=0;for(int a=0;a<3;a++)e+=(P[3*i+a]-c[a])*(P[3*i+a]-c[a]);if(e>r)r=e;}r=sqrtf(r)*ks/k;
 int sy=d[2],sx=d[1]*sy;float hi[3];for(int a=0;a<3;a++)hi[a]=lo[a]+st*(d[a]-1);
 for(int f=0;f<nf;f++){const float*A=Rp+9*f,*B=Rs+9*f;float M[9],t[3];
  for(int i=0;i<3;i++){for(int j=0;j<3;j++)M[3*i+j]=(B[3*i]*A[3*j]+B[3*i+1]*A[3*j+1]+B[3*i+2]*A[3*j+2])*ks/k;t[i]=(B[3*i]*(tp[3*f]-ts[3*f])+B[3*i+1]*(tp[3*f+1]-ts[3*f+1])+B[3*i+2]*(tp[3*f+2]-ts[3*f+2]))/k;}
  float e=0;for(int a=0;a<3;a++){float x=M[3*a]*c[0]+M[3*a+1]*c[1]+M[3*a+2]*c[2]+t[a],g=x<lo[a]?lo[a]-x:x>hi[a]?x-hi[a]:0;e+=g*g;}
  float best=0;int cnt=0,bi=-1;if(e<r*r)for(int i=0;i<n;i++){const float*p=P+3*i;float q[3];int ok=1;for(int a=0;a<3;a++){q[a]=(M[3*a]*p[0]+M[3*a+1]*p[1]+M[3*a+2]*p[2]+t[a]-lo[a])/st;ok&=q[a]>=0&&q[a]<d[a]-1;}if(!ok)continue;
   int x=q[0],y=q[1],z=q[2];float u=q[0]-x,v=q[1]-y,w=q[2]-z;const float*g=F+x*sx+y*sy+z;
   float w0=(g[0]*(1-u)+g[sx]*u)*(1-v)+(g[sy]*(1-u)+g[sx+sy]*u)*v,w1=(g[1]*(1-u)+g[sx+1]*u)*(1-v)+(g[sy+1]*(1-u)+g[sx+sy+1]*u)*v,s=(w0*(1-w)+w1*w)*k;if(s>best){best=s;bi=i;}if(s>.02f)cnt++;}
  idx[f]=bi;if(best>out[f])out[f]=best;frac[f]+=cnt;}}
