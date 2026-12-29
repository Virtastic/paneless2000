; [arguments] in brackets, current folder, exit code = number of characters
org 100h
 mov dl,'['
 mov ah,2
 int 21h
 xor cx,cx
 mov cl,[80h]
 mov dx,81h
 mov bx,1
 mov ah,40h
 int 21h
 mov dx,e
 mov ah,9
 int 21h
 mov ah,19h
 int 21h
 add al,'A'
 mov dl,al
 mov ah,2
 int 21h
 mov dx,c
 mov ah,9
 int 21h
 mov si,buf
 xor dl,dl
 mov ah,47h
 int 21h
 mov si,buf
.l: lodsb
 or al,al
 jz .x
 mov dl,al
 mov ah,2
 int 21h
 jmp .l
.x: mov dx,e2
 mov ah,9
 int 21h
 mov al,[80h]
 mov ah,4ch
 int 21h
e db ']',13,10,'$'
c db ':\$'
e2 db 13,10,'$'
buf resb 80
