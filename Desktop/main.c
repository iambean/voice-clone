#include <sys/types.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/clonefile.h>
#include <unistd.h>
#include <signal.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <fcntl.h>
#include <time.h>
#include <errno.h>
#include <mach-o/dyld.h>
#ifdef REMOTE
#include "health.h"
#define JOBS 3
#else
#define JOBS 1
#endif
static volatile sig_atomic_t stop;
static void done(int s){stop=1;}
static pid_t pid[3];
static time_t due[3],since[3];
static void reap(void){
    int status;pid_t n;
    while((n=waitpid(-1,&status,WNOHANG))>0)
        for(int i=0;i<JOBS;i++)if(n==pid[i]){
            pid[i]=0;due[i]=time(NULL)+6;
            fprintf(stderr,"component %d exited: %d\n",i,status);
        }
}
int main(int argc,char **argv){
    if(argc!=2||strcmp(argv[1],"--background")){
        execl("/usr/bin/open","open","http://127.0.0.1:" PORT_STRING "/",NULL);
        return 1;
    }
    umask(077);setenv("PATH",STUDIO "/.tools:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",1);
    setenv("PORT", PORT_STRING, 1);
    setenv("VOICE_STUDIO_HOME", DATA_DIR, 1);
    char exe[4096],api[4352];uint32_t len=sizeof exe;
    if(_NSGetExecutablePath(exe,&len))return 1;
    *strrchr(exe,'/')=0;
    snprintf(api,sizeof api,"%s/../Helpers/声线工作台·合成服务",exe);
    char *svc[]={api,PYTHON_BIN,"-u",STUDIO "/server.py","--no-open",NULL};
#ifdef REMOTE
    char auth[4352];
    snprintf(auth,sizeof auth,"%s/../Helpers/声线工作台·身份验证",exe);
    char *tunnel=REMOTE "/desktop/声线工作台·远程隧道";
    char *temp=REMOTE "/desktop/new-cloudflared";
    char *source=realpath("/opt/homebrew/bin/cloudflared",NULL);
    if(source){
        unlink(temp);
        if(clonefile(source,temp,0)==0)rename(temp,tunnel);
        free(source);
    }

    char *gate[]={auth,REMOTE "/.venv/bin/python","-u","gateway.py",NULL};
    char *tun[]={tunnel,"tunnel","--no-autoupdate","--protocol","http2","--metrics","127.0.0.1:28766","run","--token-file",REMOTE "/tunnel.token",NULL};
    char **jobs[]={svc,gate,tun};
#else
    char **jobs[]={svc};
#endif
    char *logs[]={"studio.log","gateway.log","tunnel.log"};
    signal(SIGTERM,done);signal(SIGINT,done);signal(SIGHUP,done);
#ifdef REMOTE
    time_t next_check=0,terminating=0; int failures=0;
#endif
    while(!stop){
        reap();
        time_t now=time(NULL);
#ifdef REMOTE
        if(pid[2] && terminating && now-terminating>=12)kill(pid[2],SIGKILL);
        if(pid[2] && !terminating && now>=next_check){
            next_check=now+10;
            if(tunnel_ready())failures=0;
            else if(++failures>=3){
                fprintf(stderr,"Tunnel not ready on three checks, restarting only connector\n");
                kill(pid[2],SIGTERM);
                terminating=now;
            }
        }
#endif
        for(int i=0;i<JOBS;i++){
            if(i==2&&(!pid[0]||!pid[1]||now-since[0]<2||now-since[1]<2)){
                if(pid[2])kill(pid[2],SIGTERM);
                continue;
            }
            if(pid[i]||now<due[i])continue;
            pid_t p=fork();
            if(p<0)continue;
            if(!p){
                signal(SIGTERM,SIG_DFL);signal(SIGINT,SIG_DFL);signal(SIGHUP,SIG_DFL);
                if(chdir(LOG_DIR))_exit(1);
                int fd=open(logs[i],O_CREAT|O_APPEND|O_WRONLY,0600);
                if(fd<0)_exit(1);
                dup2(fd,1);dup2(fd,2);close(fd);
                if(!i&&chdir(DATA_DIR))_exit(1);
                execv(jobs[i][0],jobs[i]);perror("exec");_exit(1);
            }
            since[i]=now;pid[i]=p;
#ifdef REMOTE
            if(i==2){next_check=now+20;failures=0;terminating=0;}
#endif
        }
        sleep(1);
    }
    for(int i=2;i>=0;--i)if(pid[i])kill(pid[i],SIGTERM);
    for(int i=0;i<60&&(pid[0]||pid[1]||pid[2]);i++){reap();usleep(100000);}
    return 0;
}
