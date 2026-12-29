; never ends by itself, reads no keys (Ctrl+C)
org 100h
.a: mov ah,2
 mov dl,'.'
 int 21h
 mov cx,18
.w: hlt
 loop .w
 jmp .a
