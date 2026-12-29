; a full-screen text program: writes to the video memory, reads keys with INT 16h until Esc, shows a mouse pointer and its clicks
org 100h
 cld
 mov ax,3
 int 10h
 mov ax,0b800h
 mov es,ax
 xor di,di
 mov ax,1fb0h
 mov cx,2000
 rep stosw
 mov di,(5*80+10)*2
 mov ah,4eh
 mov si,t
 call p
 mov ax,0
 int 33h
 mov ax,1
 int 33h
 mov di,(8*80+10)*2
.k: mov ax,3
 int 33h
 test bl,1
 jz .n
 push di
 shr cx,3
 shr dx,3
 imul di,dx,160
 add di,cx
 add di,cx
 mov ax,0adbh
 mov [es:di],ax
 pop di
.n: mov ah,1
 int 16h
 jz .k
 mov ah,0
 int 16h
 cmp al,27
 je .x
 push ax
 mov bl,ah
 mov ah,70h
 stosw
 mov al,bl
 call hex
 mov ax,1f20h
 stosw
 pop ax
 jmp .k
.x: mov ax,2
 int 33h
 mov ax,3
 int 10h
 mov ax,4c1bh
 int 21h
hex: push ax
 shr al,4
 call .1
 pop ax
 and al,15
.1: cmp al,10
 sbb al,69h
 das
 mov ah,1eh
 stosw
 ret
p: lodsb
 or al,al
 jz .e
 stosw
 jmp p
.e: ret
t db ' Full screen: keys show here, Esc ends ',0
