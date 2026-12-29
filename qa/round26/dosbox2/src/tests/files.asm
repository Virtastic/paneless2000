; makes a file with a lng name in the current folder, a short one, reads it back, tries the root of C:
org 100h
 mov ax,716ch
 mov bx,2
 mov cx,0
 mov dx,12h
 mov si,lng
 int 21h
 jc e
 mov bx,ax
 mov cx,5
 mov dx,t
 mov ah,40h
 int 21h
 mov ah,3eh
 int 21h
 mov dx,sh
 mov cx,0
 mov ah,3ch
 int 21h
 jc e
 mov bx,ax
 mov cx,5
 mov dx,t
 mov ah,40h
 int 21h
 mov ah,3eh
 int 21h
 mov dx,sh
 mov ax,3d00h
 int 21h
 jc e
 mov bx,ax
 mov dx,buf
 mov cx,5
 mov ah,3fh
 int 21h
 mov dx,ok
 mov ah,9
 int 21h
 mov dx,rt
 mov cx,0
 mov ah,3ch
 int 21h
 jnc bad
 cmp ax,5
 jne bad
 mov dx,dn
 mov ah,9
 int 21h
 mov ax,4c00h
 int 21h
bad: mov dx,bd
 jmp q
e: mov dx,er
q: mov ah,9
 int 21h
 mov ax,4c01h
 int 21h
lng db 'A lng file name.txt',0
sh db 'SHORT.TXT',0
rt db 'C:\ROOT.TXT',0
t db 'text',10
ok db 'read: '
buf db '     ',13,10,'$'
dn db 'C:\: access denied',13,10,'$'
bd db 'C:\: wrong',13,10,'$'
er db 'error',13,10,'$'
