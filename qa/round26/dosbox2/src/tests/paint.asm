; graphics 13h with a mouse: draws where the left button is down, a key ends
org 100h
 mov ax,13h
 int 10h
 xor ax,ax
 int 33h
 mov ax,1
 int 33h
.a: mov ah,1
 int 16h
 jnz .x
 mov ax,3
 int 33h
 test bl,1
 jz .a
 push cx
 push dx
 mov ax,2
 int 33h
 pop dx
 pop cx
 shr cx,1
 mov ax,0a000h
 mov es,ax
 mov ax,320
 mul dx
 add ax,cx
 mov di,ax
 mov ax,0c0ch
 mov [es:di],ax
 mov [es:di+320],ax
 mov ax,1
 int 33h
 jmp .a
.x: mov ax,3
 int 10h
 int 20h
