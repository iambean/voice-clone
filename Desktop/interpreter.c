#include <stdlib.h>
#include <dlfcn.h>
#include <stdio.h>
int main(int argc,char **argv){
    if(argc<3)return 64;
    void *p=dlopen(PYLIB,RTLD_NOW|RTLD_GLOBAL);
    if(!p){fprintf(stderr,"%s\n",dlerror());return 1;}
    int (*run)(int,char**)=dlsym(p,"Py_BytesMain");
    if(!run)return 1;
    setenv("__PYVENV_LAUNCHER__",argv[1],1);
    return run(argc-1,argv+1);
}
