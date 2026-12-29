; how many rows and how much memory (INT 12h, first free block) the machine has; waits for a key
org 100h
 mov ax,40h
 mov es,ax
 xor ax,ax
 mov al,[es:84h]
 inc ax
 call n
 int 12h
 call n
 mov ah,48h
 mov bx,0ffffh
 int 21h
 mov ax,[2]
 mov cl,6
 shr ax,cl
 call n
 mov ah,0
 int 16h
 int 20h
n: mov bx,10
 xor cx,cx
.d: xor dx,dx
 div bx
 push dx
 inc cx
 test ax,ax
 jnz .d
.p: pop dx
 add dl,'0'
 mov ah,2
 int 21h
 loop .p
 mov dl,' '
 int 21h
 ret
