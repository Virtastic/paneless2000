; standard input -> standard output in capitals (a filter)
org 100h
.n: mov bx,0
 mov cx,512
 mov dx,buf
 mov ah,3fh
 int 21h
 jc .x
 or ax,ax
 jz .x
 mov cx,ax
 mov si,buf
.l: cmp byte [si],'a'
 jb .k
 cmp byte [si],'z'
 ja .k
 and byte [si],0dfh
.k: inc si
 loop .l
 mov cx,ax
 mov bx,1
 mov dx,buf
 mov ah,40h
 int 21h
 jmp .n
.x: mov ax,4c00h
 int 21h
buf resb 512
