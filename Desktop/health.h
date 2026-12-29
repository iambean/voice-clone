#include <arpa/inet.h>
#include <sys/socket.h>
// cloudflared /ready returns 200 only while connected to an edge.
static int tunnel_ready(void){
    int fd=socket(AF_INET,SOCK_STREAM,0);
    if(fd<0)return 0;
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons(28766),.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    struct timeval timeout={1,0};
    int on=1,ok=0;
    setsockopt(fd,SOL_SOCKET,SO_NOSIGPIPE,&on,sizeof on);
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout);
    setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof timeout);
    const char req[]="GET /ready HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n";
    char line[12]={0};
    if(!connect(fd,(struct sockaddr*)&addr,sizeof addr) &&
       send(fd,req,sizeof(req)-1,0)==sizeof(req)-1 &&
       recv(fd,line,sizeof line,MSG_WAITALL)==sizeof line)
        ok=!memcmp(line,"HTTP/1.",7)&&!memcmp(line+8," 200",4);
    close(fd);return ok;
}
