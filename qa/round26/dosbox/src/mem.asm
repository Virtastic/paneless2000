; MEM.COM for the Command Prompt's MEM: says what the MS-DOS machine really has, in the lines of Windows 2000's MEM.
; build: nasm -f bin mem.asm -o MEM.COM
org 100h
cpu 386
        mov ah, 9
        mov dx, nl
        int 21h
        int 12h                         ; conventional memory, KB
        movzx eax, ax
        shl eax, 10
        push eax
        mov dx, t1
        call line
        pop eax
        mov dx, t2
        call line
        mov ax, [2]                     ; from this program to the end of its block
        mov bx, cs
        sub ax, bx
        movzx eax, ax
        shl eax, 4
        mov dx, t3
        call line
        mov ah, 9
        mov dx, nl
        int 21h
        mov al, 18h                     ; extended memory as the setup memory has it, KB
        out 70h, al
        in al, 71h
        mov ah, al
        mov al, 17h
        out 70h, al
        in al, 71h
        test ax, ax
        jz .xms
        movzx eax, ax
        shl eax, 10
        mov dx, t4
        call line
        mov ah, 88h
        int 15h
        jc .none
        jmp .has
.none:  xor ax, ax
.has:   movzx eax, ax
        shl eax, 10
        mov dx, t5
        call line
.xms:   mov ax, 4300h
        int 2fh
        cmp al, 80h
        jne .end
        mov ax, 4310h
        int 2fh
        mov [xms], bx
        mov [xms+2], es
        push cs
        pop es
        mov ah, 8
        call far [xms]
        movzx eax, dx                   ; all that is free
        shl eax, 10
        mov dx, t6
        call line
        mov ax, 3306h                   ; is DOS itself in the high memory area?
        int 21h
        test dh, 10h
        mov dx, h1
        jnz .hma
        mov ah, 1
        mov dx, 0ffffh
        call far [xms]
        mov dx, h2
        test ax, ax
        jz .used
        mov ah, 2
        call far [xms]
        mov dx, h3
        jmp .hma
.used:  cmp bl, 91h                     ; in use; anything else: there is none
        jne .end
.hma:   mov ah, 9
        int 21h
.end:   mov ax, 4c00h
        int 21h

line:   push dx                         ; EAX in ten places, then the text DX
        mov di, num+10
        mov ebx, 10
.d:     xor edx, edx
        div ebx
        add dl, '0'
        dec di
        mov [di], dl
        test eax, eax
        jnz .d
.f:     cmp di, num
        je .p
        dec di
        mov byte [di], ' '
        jmp .f
.p:     mov ah, 9
        mov dx, num
        int 21h
        pop dx
        mov ah, 9
        int 21h
        ret

num     db '          $'
nl      db 13, 10, '$'
t1      db ' bytes total conventional memory', 13, 10, '$'
t2      db ' bytes available to MS-DOS', 13, 10, '$'
t3      db ' largest executable program size', 13, 10, '$'
t4      db ' bytes total contiguous extended memory', 13, 10, '$'
t5      db ' bytes available contiguous extended memory', 13, 10, '$'
t6      db ' bytes available XMS memory', 13, 10, '$'
h1      db '           MS-DOS resident in High Memory Area', 13, 10, '$'
h2      db '           High Memory Area in use', 13, 10, '$'
h3      db '           64Kb High Memory Area available', 13, 10, '$'
xms     dd 0
