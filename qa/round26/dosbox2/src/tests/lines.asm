; 60 numbered lines through the BIOS (INT 10h, 0Eh)
org 100h
 mov cx,60
 mov bp,1
.l: mov ax,bp
 aam
 add ax,3030h
 push ax
 mov al,ah
 call c
 pop ax
 call c
 mov si,t
.s: lodsb
 or al,al
 jz .d
 call c
 jmp .s
.d: inc bp
 loop .l
 int 20h
c: mov ah,0eh
 mov bx,7
 int 10h
 ret
t db ' line through the BIOS',13,10,0
