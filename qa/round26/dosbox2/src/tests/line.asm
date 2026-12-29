; asks a line with INT 21h, 0Ah, and says it back
org 100h
 mov dx,q
 mov ah,9
 int 21h
 mov dx,b
 mov ah,0ah
 int 21h
 mov dx,a
 mov ah,9
 int 21h
 xor cx,cx
 mov cl,[b+1]
 mov dx,b+2
 mov bx,1
 mov ah,40h
 int 21h
 mov dx,n
 mov ah,9
 int 21h
 int 20h
q db 'Your name? $'
a db 13,10,'Hello, $'
n db 13,10,'$'
b db 60,0
 resb 62
