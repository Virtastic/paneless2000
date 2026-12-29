; text by DOS, exit code 7
org 100h
 mov dx,m
 mov ah,9
 int 21h
 mov ax,4c07h
 int 21h
m db 'Hello from MS-DOS',13,10,'$'
