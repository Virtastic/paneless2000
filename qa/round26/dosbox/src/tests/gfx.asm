; mode 13h: 256 colours, moving bar, ends with a key
org 100h
 mov ax,13h
 int 10h
 mov ax,0a000h
 mov es,ax
.f: xor di,di
 mov dx,200
.y: mov cx,320
 mov al,dl
 add al,[t]
.x: stosb
 inc al
 loop .x
 dec dx
 jnz .y
 inc byte [t]
 mov dx,3dah
.a: in al,dx
 test al,8
 jnz .a
.b: in al,dx
 test al,8
 jz .b
 mov ah,1
 int 16h
 jz .f
 mov ah,0
 int 16h
 mov [k],al
 mov ax,3
 int 10h
 mov dx,m
 mov ah,9
 int 21h
 mov al,[k]
 mov ah,4ch
 int 21h
t db 0
k db 0
m db 'Back in text',13,10,'$'
