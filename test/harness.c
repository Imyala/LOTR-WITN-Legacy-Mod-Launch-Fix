// ============================================================
//  War in the North - Launch Fix (graphics card selection)
//  Author:  Imyala
//  Version: 0.3 (test build)
//  Home:    https://github.com/Imyala/LOTR-WITN-Legacy-Mod-Launch-Fix
//  Licensed under MIT. Copyright (c) 2026 Imyala.
//  Keep this header intact in forks and redistributions.
// ============================================================
// Test bench for the launch fix - runs on any x86-64 Linux, no game PC
// needed.  It maps a witn.exe at its own base address, swaps the two
// DirectX imports the card-choosing code uses for stand-ins, and then runs
// the GAME'S OWN card-choosing and resolution-list code against a made-up
// set of graphics cards.  A stock witn.exe crashes here at the same address
// as on the affected PCs; a fixed one does not.
//
//     ./test.sh <stock witn.exe> <fixed witn.exe>
//
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <signal.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <ucontext.h>
#define MS __attribute__((ms_abi))
typedef int32_t HR;
#define NOTFOUND ((HR)0x887A0002)
#define UNSUPP   ((HR)0x887A0004)

static uint8_t *img; static uint64_t base; static uint32_t imgsize;

typedef struct Obj { void **vtbl; const char *name; int refs; int kind;
  uint64_t vram; uint32_t maxfl; int has_out; int software; } Obj;
static Obj factory, output, cards[8]; static int ncards;
static int order_perf[8], order_plain[8];
static int n_enumout, n_getparent, n_enumadapters, n_createdev;

static MS HR trap(void *self){ fprintf(stdout,"   !! unexpected COM call on %s\n",((Obj*)self)->name); fflush(stdout); _exit(3);} 
static MS uint32_t addref(Obj *o){ return ++o->refs; }
static MS uint32_t release(Obj *o){ return --o->refs; }
static MS HR qi(Obj *o, void *riid, void **pp){ o->refs++; *pp=o; return 0; }
static MS HR f_enumadapters(Obj *f, uint32_t i, void **pp){ n_enumadapters++; if(i>=(uint32_t)ncards){*pp=0;return NOTFOUND;} Obj*c=&cards[order_plain[i]]; c->refs++; *pp=c; return 0; }
static MS HR f_enumpref(Obj *f, uint32_t i, int pref, void *riid, void **pp){ if(pref!=2){printf("   !! preference %d\n",pref);} if(i>=(uint32_t)ncards){*pp=0;return NOTFOUND;} Obj*c=&cards[order_perf[i]]; c->refs++; *pp=c; return 0; }
static MS HR a_getparent(Obj *a, void *riid, void **pp){ n_getparent++; factory.refs++; *pp=&factory; return 0; }
static MS HR a_enumoutputs(Obj *a, uint32_t i, void **pp){ n_enumout++; if(i==0 && a->has_out){ output.refs++; *pp=&output; return 0;} *pp=0; return NOTFOUND; }
static MS HR a_getdesc1(Obj *a, uint8_t *d){ memset(d,0,0x138); memcpy(d+0x100,"\x11\x11\0\0\x22\x22\0\0\x33\x33\0\0\x44\0\0\0",16); memcpy(d+0x110,&a->vram,8); uint32_t fl=a->software?2:0; memcpy(d+0x130,&fl,4); return 0; }
static MS HR o_modes(Obj *o, int fmt, uint32_t flags, uint32_t *n, void *modes){ *n=0; return 0; }
static MS HR fake_create_device(Obj *a, uint32_t level, void *riid, void **pp){ n_createdev++; if(!a) return UNSUPP; if(a->maxfl>=level) return pp?0:1; return UNSUPP; }
static MS HR fake_create_factory(uint32_t flags, void *riid, void **pp){ factory.refs++; *pp=&factory; return 0; }

static void *vt_factory[40], *vt_card[40], *vt_out[40];
static void setup_vt(void){ for(int i=0;i<40;i++){vt_factory[i]=vt_card[i]=vt_out[i]=trap;}
  vt_factory[0]=qi; vt_factory[1]=addref; vt_factory[2]=release; vt_factory[7]=f_enumadapters; vt_factory[29]=f_enumpref;
  vt_card[0]=qi; vt_card[1]=addref; vt_card[2]=release; vt_card[6]=a_getparent; vt_card[7]=a_enumoutputs; vt_card[10]=a_getdesc1;
  vt_out[0]=qi; vt_out[1]=addref; vt_out[2]=release; vt_out[8]=o_modes;
  factory.vtbl=vt_factory; factory.name="factory"; output.vtbl=vt_out; output.name="monitor"; }
static void card(const char*name,uint64_t mb,uint32_t fl,int out,int sw){ Obj*c=&cards[ncards++]; c->vtbl=vt_card; c->name=name; c->vram=mb<<20; c->maxfl=fl; c->has_out=out; c->software=sw; }

static void onsegv(int sig, siginfo_t *si, void *uc){ ucontext_t*u=uc; uint64_t rip=u->uc_mcontext.gregs[REG_RIP];
  if(rip>=base && rip<base+imgsize) printf("   CRASH: access violation at witn.exe+0x%lX reading address %p\n",(unsigned long)(rip-base),si->si_addr);
  else printf("   CRASH at %p (outside the game)\n",(void*)rip);
  fflush(stdout); _exit(2); }

static uint32_t rd32(const uint8_t*p){uint32_t v;memcpy(&v,p,4);return v;}
static void patch_iat(const char *dll, const char *fn, int ordinal, void *to){
  uint32_t pe=rd32(img+0x3c); uint8_t*opt=img+pe+24; uint32_t imp=rd32(opt+112+8);
  for(uint8_t*d=img+imp; rd32(d+12); d+=20){ if(strcasecmp((char*)img+rd32(d+12),dll)) continue;
    uint64_t*ilt=(uint64_t*)(img+(rd32(d)?rd32(d):rd32(d+16))); uint64_t*iat=(uint64_t*)(img+rd32(d+16));
    for(int i=0; ilt[i]; i++){ int hit = (ilt[i]>>63) ? ((int)(ilt[i]&0xFFFF)==ordinal) : !strcmp((char*)img+(ilt[i]&0x7FFFFFFF)+2,fn);
      if(hit){ iat[i]=(uint64_t)to; return; } } }
  printf("import %s!%s not found\n",dll,fn); exit(1); }

int main(int argc,char**argv){
  if(argc<6){fprintf(stderr,"usage: harness exe choice_rva check_rva routine_rva scenario\n");return 1;}
  FILE*f=fopen(argv[1],"rb"); fseek(f,0,SEEK_END); long n=ftell(f); fseek(f,0,SEEK_SET); uint8_t*file=malloc(n); if(fread(file,1,n,f)!=(size_t)n) return 1;
  uint32_t pe=rd32(file+0x3c); int nsec=file[pe+6]|file[pe+7]<<8; int optsz=file[pe+20]|file[pe+21]<<8; uint8_t*opt=file+pe+24;
  memcpy(&base,opt+24,8); imgsize=rd32(opt+56);
  img=mmap((void*)base,imgsize,PROT_READ|PROT_WRITE|PROT_EXEC,MAP_PRIVATE|MAP_ANONYMOUS|MAP_FIXED_NOREPLACE,-1,0);
  if(img!=(void*)base){perror("mmap");return 1;}
  memcpy(img,file,rd32(opt+60));
  for(int i=0;i<nsec;i++){uint8_t*s=opt+optsz+40*i; memcpy(img+rd32(s+12),file+rd32(s+20),rd32(s+16));}
  patch_iat("d3d12.dll","D3D12CreateDevice",101,fake_create_device);
  patch_iat("dxgi.dll","CreateDXGIFactory2",-1,fake_create_factory);
  setup_vt();
  uint64_t choice=base+strtoul(argv[2],0,16), check=base+strtoul(argv[3],0,16), routine=strtoul(argv[4],0,16); int sc=atoi(argv[5]);
  const char *title="";
  #define ORD(arr,...) do{int t[]={__VA_ARGS__}; memcpy(arr,t,sizeof t);}while(0)
  switch(sc){
   case 1: title="laptop from the crash report: Windows has the game on the NVIDIA chip (MX110 11_0 holds the monitor), Intel UHD 620 12_1 has none";
           card("GeForce MX110",2001,0xB000,1,0); card("Intel UHD 620",128,0xC100,0,0); card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0,1,2); ORD(order_plain,0,1,2); break;
   case 2: title="same laptop set to Power saving: Intel UHD 620 holds the monitor";
           card("GeForce MX110",2001,0xB000,0,0); card("Intel UHD 620",128,0xC100,1,0); card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0,1,2); ORD(order_plain,1,0,2); break;
   case 3: title="desktop, one card, monitor on it (RTX 5060 Ti 16 GB)";
           card("RTX 5060 Ti",16000,0xC200,1,0); card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0,1); ORD(order_plain,0,1); break;
   case 4: title="laptop with a modern NVIDIA chip, Windows has the game on the built-in chip (monitor listed there)";
           card("RTX 4060 Laptop",8000,0xC200,0,0); card("Intel Iris Xe",128,0xC100,1,0); card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0,1,2); ORD(order_plain,1,0,2); break;
   case 5: title="same laptop, Windows has the game on the NVIDIA chip (monitor listed there)";
           card("RTX 4060 Laptop",8000,0xC200,1,0); card("Intel Iris Xe",128,0xC100,0,0); card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0,1,2); ORD(order_plain,0,1,2); break;
   case 6: title="desktop with only a feature-level-11 card (GTX 760)";
           card("GTX 760",2000,0xB000,1,0); card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0,1); ORD(order_plain,0,1); break;
   case 7: title="desktop, two 12_0 cards, monitors on both";
           card("RX 6600",8000,0xC100,1,0); card("RTX 3080",10000,0xC200,1,0); ORD(order_perf,0,1); ORD(order_plain,0,1); break;
   case 8: title="desktop, two 12_0 cards, monitor on the smaller one only";
           card("RTX 5080",16000,0xC200,0,0); card("RTX 3060",12000,0xC200,1,0); ORD(order_perf,0,1); ORD(order_plain,1,0); break;
   case 9: title="no usable card at all (software driver only)";
           card("Basic Render Driver",0,0xC100,0,1); ORD(order_perf,0); ORD(order_plain,0); break;
   case 10: title="12_0 card that reports no dedicated video memory, monitor on it";
           card("Virtual GPU",0,0xC000,1,0); ORD(order_perf,0); ORD(order_plain,0); break;
   case 11: title="two identical cards, monitor on the second";
           card("Card A",8000,0xC100,0,0); card("Card B",8000,0xC100,1,0); ORD(order_perf,0,1); ORD(order_plain,1,0); break;
   default: return 1; }
  printf("%2d. %s\n",sc,title); fflush(stdout);
  struct sigaction sa; memset(&sa,0,sizeof sa); sa.sa_sigaction=onsegv; sa.sa_flags=SA_SIGINFO; sigaction(SIGSEGV,&sa,0); sigaction(SIGBUS,&sa,0); sigaction(SIGILL,&sa,0); sigaction(SIGTRAP,&sa,0);
  Obj *picked=((MS Obj*(*)(void))choice)();
  printf("   card picked: %s\n",picked?picked->name:"(none)"); fflush(stdout);
  static uint8_t buf[0x400];
  ((MS void*(*)(void*,Obj*))check)(buf,picked);
  printf("   resolution list built - no crash   (monitor refs %d)\n",output.refs); fflush(stdout);
  if(routine){ void *out=(void*)0x1234; int before=output.refs;
    ((MS void(*)(Obj*,uint32_t,void**))(base+routine))(picked,0,&out);
    printf("   full-screen path: monitor %s\n", out==&output?"found":(out?"??":"none")); if(out==&output) output.refs--; (void)before; }
  printf("   refs: factory %d, monitor %d,",factory.refs,output.refs); for(int i=0;i<ncards;i++) printf(" %s %d%s",cards[i].name,cards[i].refs,i+1<ncards?",":"\n");
  return 0; }
