; vdm.asm - the DOS side of the MS-DOS subsystem: stays below the program, tells dosview.c what the text screen shows,
; which lines have left it at the top and when the program wants a key. Assemble: nasm -f bin vdm.asm -o VDM.COM
        cpu 386
        org 100h
%define ROWS_MAX 50
%define RING 32                         ; lines that have left the screen and are still to be taken
        jmp start

        align 16, db 0
box:                                    ; the letter box: dosview.c has the same table (struct box)
magic   times 16 db 0                   ; +0  written at the start, so that the file itself does not contain it
linear  dd 0                            ; +16 address of this table in the machine's memory
state   dw 0                            ; +20 0 not ready, 1 waits for the program's name, 2 name is there, 3 runs, 4 over, 5 did not start
rc      dw 0                            ; +22 exit code (AL) and kind of end (AH)
wants   dd 0                            ; +24 counts every look for a key
inwait  db 0                            ; +28 waits for a key now
graph   db 0                            ; +29 graphics mode
mode    db 3                            ; +30
polls   db 0                            ; +31 1: idle detection off
ticks   dd 0                            ; +32
seq     dw 0                            ; +36 odd: the picture is being changed
cur     dw 0                            ; +38 cursor place
shape   dw 0                            ; +40 cursor lines
cols    dw 80                           ; +42
rows    dw 25                           ; +44
head    dw 0                            ; +46 lines given
tail    dw 0                            ; +48 lines taken (written by dosview.c)
drive   dw 2                            ; +50
envseg  dw 0                            ; +52 the block for the environment
envlen  dw 0                            ; +54
curset  dw 0                            ; +56 where the cursor starts
mouse   db 0                            ; +58 the program shows a mouse pointer
key9    db 0                            ; +59 the program has a keyboard routine of its own
limit   dw 1000                         ; +60 looks for a key in one tick before the machine rests
idle    dw 0                            ; +62 it only looks for keys, again and again: the machine rests
pring   dw ring                         ; +64
pscreen dw screen                       ; +66
sync    dw 0                            ; +68 dosview.c is there: a full ring waits for it
vlines  dw 0                            ; +70 43 or 50 lines from the start
conv    dw 0                            ; +72 KB of conventional memory for the program, 0: all there is
shown   dw 0                            ; +74 head when the picture was taken: later lines are still in it
pics    dw 0                            ; +76 pictures taken; before the first one the place holds what dosrun.py gave
xms     dw 0                            ; +78 KB of extended memory for the program, 0: all there is
ems     dw 0                            ; +80 pages of expanded memory, 0: all there is
brk     dw 0                            ; +82 Ctrl+C was pressed while the program read no keys
        align 16, db 0

prog    times 80 db 0
tail_   times 130 db 0
execb   dw 0
        dw tail_, 0
        dw 5ch, 0
        dw 6ch, 0
old8    dd 0
old9    dd 0
old10   dd 0
old16   dd 0
old21   dd 0
old29   dd 0
old33   dd 0
old2f   dd 0
old67   dd 0
oldx    dd 0                            ; the entry of the XMS driver
xused   dw 0                            ; KB and pages the program has
eused   dw 0
count   dw 0                            ; looks for a key without finding one
inshot  db 0
outer   db 0                            ; this is the call of DOS; the BIOS that DOS uses for it comes here once more
given   db 0                            ; the line of this character is kept already
rowseg  dw 0b800h
savess  dw 0
savesp  dw 0

; ---------------------------------------------------------------- the picture
shot:                                   ; all registers kept; interrupts as they are
        pushf
        cli
        cmp byte [cs:inshot], 0
        jne .no
        cmp word [cs:state], 3
        jne .no
        mov byte [cs:inshot], 1
        cld
        pushad
        push ds
        push es
        push cs
        pop es
        xor ax, ax
        mov ds, ax
        mov eax, [36]                   ; INT 9
        cmp eax, [cs:old9]
        setne [cs:key9]
        mov ax, 40h
        mov ds, ax
        mov al, [49h]
        and al, 7fh
        mov [cs:mode], al
        inc word [cs:seq]
        cmp byte [cs:graph], 0
        jne .done
        mov ax, [4ah]
        mov [cs:cols], ax
        movzx bx, byte [84h]
        inc bx
        cmp bx, ROWS_MAX
        jbe .r
        mov bx, ROWS_MAX
.r:     mov [cs:rows], bx
        mul bx
        mov cx, ax
        cmp cx, 80*ROWS_MAX
        jbe .c
        mov cx, 80*ROWS_MAX
.c:     movzx bx, byte [62h]
        add bx, bx
        mov ax, [50h+bx]
        mov [cs:cur], ax
        mov ax, [60h]
        mov [cs:shape], ax
        mov si, [4eh]
        mov ax, [cs:rowseg]
        mov ds, ax
        mov di, screen
        rep movsw
        mov ax, [cs:head]
        mov [cs:shown], ax
        inc word [cs:pics]
.done:  inc word [cs:seq]
        pop es
        pop ds
        popad
        mov byte [cs:inshot], 0
.no:    popf
        ret

; the first AL lines are about to leave the screen: keep them (all registers kept)
leave_:
        pushf
        cmp byte [cs:given], 0
        je .keep
        mov byte [cs:given], 0
        jmp .out
.keep:
        cmp byte [cs:graph], 0
        jne .out
        cmp word [cs:state], 3
        jne .out
        pusha
        push ds
        push es
        cld
        xor ah, ah
        mov dx, ax                      ; how many
        mov ax, 40h
        mov ds, ax
        cmp word [4ah], 80
        jne .end
        mov si, [4eh]
        push cs
        pop es
.next:  mov bx, 200                     ; at most so many ticks for the other side
.full:  mov ax, [cs:head]
        sub ax, [cs:tail]
        cmp ax, RING
        jb .room
        cmp word [cs:sync], 0
        je .end
        call shot                       ; the other side takes lines together with a picture
        sti
        hlt
        dec bx
        jnz .full
        mov word [cs:sync], 0
        jmp .end
.room:  mov ax, [cs:head]
        and ax, RING-1
        mov cx, 160
        push dx
        mul cx
        pop dx
        mov di, ax
        add di, ring
        mov ax, [cs:rowseg]
        mov ds, ax
        mov cx, 80
        rep movsw
        inc word [cs:head]
        dec dx
        jnz .next
.end:   mov al, [cs:outer]
        mov [cs:given], al
        pop es
        pop ds
        popa
.out:   popf
        ret

; the character AL goes to the screen by way of DOS or the BIOS: does a line leave? (all registers kept)
goes:
        mov word [cs:count], 0          ; who writes is not idle, although DOS looks for Ctrl+C at every character
        mov byte [cs:idle], 0
        pusha
        push ds
        mov bx, 40h
        mov ds, bx
        movzx bx, byte [62h]
        add bx, bx
        mov dx, [50h+bx]
        cmp dh, [84h]
        jb .no
        cmp al, 10
        je .yes
        cmp al, 13
        je .no
        cmp al, 8
        je .no
        cmp al, 7
        je .no
        cmp al, 9
        jne .one
        add dl, 7
.one:   inc dl
        cmp dl, [4ah]
        jb .no
.yes:   mov al, 1
        call leave_
.no:    pop ds
        popa
        ret

setgraph:                               ; after a change of the mode
        push ax
        push ds
        mov ax, 40h
        mov ds, ax
        mov al, [49h]
        and al, 7fh
        mov word [cs:rowseg], 0b800h
        cmp al, 7
        jne .n7
        mov word [cs:rowseg], 0b000h
        jmp .text
.n7:    cmp al, 3
        jbe .text
        mov byte [cs:graph], 1
        jmp .o
.text:  mov byte [cs:graph], 0
.o:     mov [cs:mode], al
        inc word [cs:seq]
        inc word [cs:seq]
        pop ds
        pop ax
        ret

; ---------------------------------------------------------------- interrupts
int8:
        pushf
        call far [cs:old8]
        inc dword [cs:ticks]
        push ax                         ; who only looked for keys goes on resting, after few looks
        mov ax, [cs:limit]
        cmp [cs:count], ax
        jb .busy
        sub ax, 8
        jmp .set
.busy:  xor ax, ax
        mov [cs:idle], al
.set:   mov [cs:count], ax
        pop ax
        call shot
        iret

int10:
        cmp ah, 0
        je .set
        cmp ah, 4fh
        je .set
        cmp ah, 11h
        je .set
        cmp ah, 0eh
        je .tty
        cmp ah, 6
        jne .old
        test al, al
        jz .old
        cmp cx, 0
        jne .old
        cmp dl, 79
        jb .old
        call leave_                     ; scroll the whole window up
.old:   jmp far [cs:old10]
.tty:   call goes
        jmp .old
.set:   pushf
        call far [cs:old10]
        pushf
        call setgraph
        popf
        retf 2

int29:
        cmp byte [cs:given], 0
        jne .in
        mov byte [cs:outer], 1
        call goes
        mov byte [cs:outer], 0
        pushf
        call far [cs:old29]
        mov byte [cs:given], 0
        iret
.in:    jmp far [cs:old29]

int33:
        cmp ax, 1
        je .on
        cmp ax, 0
        je .off
        cmp ax, 2
        jne .old
.off:   mov byte [cs:mouse], 0
        cmp ax, 2
        je .text
.old:   jmp far [cs:old33]
.on:    mov byte [cs:mouse], 1
.text:  cmp byte [cs:graph], 0          ; in a console the pointer of the screen is the pointer: no block under it
        jne .old
        iret

int16:
        cmp ah, 0
        je .wait
        cmp ah, 10h
        je .wait
        cmp ah, 1
        je .look
        cmp ah, 11h
        je .look
        jmp far [cs:old16]
.wait:  inc dword [cs:wants]
        call shot
        mov byte [cs:inwait], 1
        push ds                         ; rest until there is a key, then the BIOS fetches it
        push ax
        mov ax, 40h
        mov ds, ax
.rest:  sti
        mov ax, [1ah]
        cmp ax, [1ch]
        jne .there
        hlt
        jmp .rest
.there: pop ax
        pop ds
        pushf
        call far [cs:old16]
        mov byte [cs:inwait], 0
        iret
.look:  inc dword [cs:wants]
        pushf
        call far [cs:old16]
        jnz .key
        pushf
        cmp byte [cs:polls], 0
        jne .no
        inc word [cs:count]
        push ax
        mov ax, [cs:limit]
        cmp [cs:count], ax
        pop ax
        jb .no
        call shot
        mov byte [cs:idle], 1
        sti
        hlt
.no:    popf
        sti
        retf 2
.key:   mov word [cs:count], 0
        mov byte [cs:idle], 0
        sti
        retf 2

int23:                                  ; Ctrl+C ends the program, never this one
        cmp byte [cs:running], 0
        je .no
        mov byte [cs:brk], 2            ; the end by Ctrl+C
        stc
        retf                            ; so says the book: DOS ends it
.no:    push bp
        mov bp, sp
        and byte [bp+6], 0feh
        pop bp
        iret

int28:                                  ; DOS itself waits for a key: the machine rests
        mov byte [cs:idle], 1
        sti
        hlt
        iret

iscon:                                  ; is the handle BX the screen? CF clear: yes
        push ax
        push dx
        mov ax, 4400h
        pushf
        call far [cs:old21]
        jc .no
        test dl, 80h
        jz .no
        test dl, 3
        jz .no
        clc
        jmp .o
.no:    stc
.o:     pop dx
        pop ax
        ret

int21:
        sti
        cmp byte [cs:brk], 1            ; DOS looks for Ctrl+C at these calls
        jne .go
        cmp ah, 40h
        jne .b1
        call iscon
        jc .go
        jmp .break
.b1:    cmp ah, 0
        je .go
        cmp ah, 0ch
        ja .go
.break: mov byte [cs:brk], 0
        push ax
        push bx
        mov bx, 7
        mov ax, 0e00h + '^'
        int 10h
        mov ax, 0e00h + 'C'
        int 10h
        mov ax, 0e00h + 13
        int 10h
        mov ax, 0e00h + 10
        int 10h
        pop bx
        pop ax
        mov [cs:brksp], sp
        clc
        int 23h                         ; IRET: go on; RETF with carry: the end
        jnc .b2
        cmp sp, [cs:brksp]
        je .go
        mov byte [cs:brk], 2            ; the end by Ctrl+C
        mov ax, 4c00h
        jmp .old
.b2:    mov sp, [cs:brksp]
.go:
        cmp ah, 40h
        je .write
        cmp ah, 2
        je .char
        cmp ah, 9
        je .string
        cmp ah, 6
        je .direct
        cmp ah, 0bh
        je .look
        cmp ah, 3ch
        je .make
        cmp ah, 5bh
        je .make
        cmp ah, 39h
        je .make
        cmp ah, 44h
        je .drive
        cmp ah, 4eh
        je find
        cmp ah, 4fh
        je findn
        cmp ax, 714eh
        je lfind
        cmp ax, 714fh
        je lfindn
.old:   jmp far [cs:old21]

.drive: cmp al, 8                       ; which drives there are: not the one this file comes from, no disk drive that is none
        jb .old
        cmp al, 9
        ja .old
        cmp bl, 26
        je .none
        cmp al, 8
        je .old
        push ax
        mov al, 8
        pushf
        call far [cs:old21]
        jnc .isone
        cmp ax, 15
        jne .isone
        pop ax
.none:  mov ax, 15
        sti
        stc
        retf 2
.isone: pop ax
        jmp .old

.make:  call devname                    ; LPT1 where there is no printer: no such device, and never a file with that name
        jnc .make1
        push ax
        mov ax, 3d02h
        pushf
        call far [cs:old21]
        jnc .dev
        pop ax
        mov ax, 2
        sti
        stc
        retf 2
.dev:   add sp, 2
        sti
        clc
        retf 2
.make1: pushf                           ; no right to make a file there: 5, not "not found"
        call far [cs:old21]
        jnc .made
        cmp ax, 2
        jne .m
        mov al, 5
.m:     stc
.made:  sti
        retf 2
.look:  inc dword [cs:wants]
        inc word [cs:count]
        cmp byte [cs:polls], 0
        jne .old
        push ax
        mov ax, [cs:limit]
        cmp [cs:count], ax
        pop ax
        jb .old
        call shot
        push ax
        push ds
        mov ax, 40h
        mov ds, ax
        mov ax, [1ah]
        cmp ax, [1ch]
        pop ds
        pop ax
        jne .old                        ; a key is there
        mov byte [cs:idle], 1
        hlt
        jmp .old
.direct: cmp dl, 0ffh
        je .look
.char:  push bx
        mov bx, 1
        call iscon
        pop bx
        jc .old
        push ax
        mov al, dl
        mov byte [cs:outer], 1
        mov byte [cs:given], 0
        call goes
        mov byte [cs:outer], 0
        pop ax
        pushf
        call far [cs:old21]
        mov byte [cs:given], 0
        sti
        retf 2
.string:
        push bx
        mov bx, 1
        call iscon
        pop bx
        jc .old
        push bp
        push bx
        push cx
        push si
        mov si, dx                      ; how long is it?
        xor cx, cx
.l1:    cmp byte [si], '$'
        je .l2
        inc si
        inc cx
        jnz .l1
.l2:    mov bx, 1
        push ax
        call pieces
        pop ax
        mov al, '$'
        pop si
        pop cx
        pop bx
        pop bp
        push bp
        mov bp, sp
        and byte [bp+6], 0feh
        pop bp
        iret
.write: test cx, cx
        jz .old
        call iscon
        jc .old
        push cx
        call pieces
        pop ax                          ; all of it went to the screen
        push bp
        mov bp, sp
        and byte [bp+6], 0feh
        pop bp
        iret

; ---------------------------------------------------------------- the amounts of memory the .pif allows
int2f:
        cmp ax, 4310h
        jne .old
        cmp word [cs:xms], 0
        je .old
        pushf
        call far [cs:old2f]
        mov [cs:oldx], bx
        mov [cs:oldx+2], es
        push cs
        pop es
        mov bx, xentry
        iret
.old:   jmp far [cs:old2f]

xentry: jmp short .go                   ; as the rules for this entry want it
        times 3 nop
.go:    cmp ah, 8
        je .free
        cmp ah, 88h
        je .free
        cmp ah, 9
        je .alloc
        cmp ah, 89h
        je .alloc
        cmp ah, 0ah
        je .release
        cmp ah, 0fh
        je .resize
        cmp ah, 8fh
        je .resize
        jmp far [cs:oldx]
.free:  mov byte [cs:big], ah
        call far [cs:oldx]
        push ecx
        movzx ecx, word [cs:xms]
        sub cx, [cs:xused]
        cmp byte [cs:big], 8
        jne .f32
        cmp ax, cx
        jbe .f1
        mov ax, cx
.f1:    cmp dx, cx
        jbe .f2
        mov dx, cx
.f2:    pop ecx
        retf
.f32:   cmp eax, ecx
        jbe .f3
        mov eax, ecx
.f3:    cmp edx, ecx
        jbe .f2
        mov edx, ecx
        jmp .f2
.alloc: push edx
        push ecx
        cmp ah, 9
        jne .a1
        movzx edx, dx
.a1:    movzx ecx, word [cs:xms]
        sub cx, [cs:xused]
        cmp edx, ecx
        pop ecx
        ja .none
        mov [cs:want], dx
        call far [cs:oldx]
        add sp, 4
        cmp ax, 1
        jne .r
        push dx
        mov dx, [cs:want]
        add [cs:xused], dx
        pop dx
.r:     retf
.none:  pop edx
.none2: xor ax, ax
        mov bl, 0a0h                    ; all of it is taken
        retf
.release:
        call .size
        call far [cs:oldx]
        cmp ax, 1
        jne .r
        push dx
        mov dx, [cs:want]
        sub [cs:xused], dx
        pop dx
        retf
.resize:                                ; DX handle, BX or EBX the new size
        push eax
        push ecx
        call .size
        cmp ah, 0fh
        movzx eax, bx
        je .s1
        mov eax, ebx
.s1:    movzx ecx, word [cs:xms]
        sub cx, [cs:xused]
        add cx, [cs:want]
        cmp eax, ecx
        pop ecx
        pop eax
        ja .none2
        push bx
        call far [cs:oldx]
        pop bx
        cmp ax, 1
        jne .r
        push bx
        sub bx, [cs:want]
        add [cs:xused], bx
        pop bx
        retf
.size:  push eax                        ; want := KB of the handle DX
        push ebx
        push ecx
        push edx
        mov ah, 0eh
        call far [cs:oldx]
        cmp ax, 1
        je .z
        xor dx, dx
.z:     mov [cs:want], dx
        pop edx
        pop ecx
        pop ebx
        pop eax
        ret

        align 16, db 0
emmhead times 10 db 0                   ; programs look for the driver's name at this place of the segment of INT 67h
        db 'EMMXXXX0'
emmjmp: db 0eah
        dw int67, 0
int67:
        cmp word [cs:ems], 0
        je .old
        cmp ah, 42h
        je .count
        cmp ah, 43h
        je .alloc
        cmp ah, 5ah
        je .alloc
        cmp ah, 45h
        je .free
        cmp ah, 51h
        je .resize
.old:   jmp far [cs:old67]
.count: pushf
        call far [cs:old67]
        or ah, ah
        jnz .i
        mov dx, [cs:ems]
        push dx
        sub dx, [cs:eused]
        cmp bx, dx
        jbe .c
        mov bx, dx
.c:     pop dx
.i:     iret
.alloc: push bx
        add bx, [cs:eused]
        jc .no
        cmp bx, [cs:ems]
        ja .no
        pop bx
        push bx
        pushf
        call far [cs:old67]
        pop bx
        or ah, ah
        jnz .i
        add [cs:eused], bx
        iret
.no:    pop bx
        mov ah, 88h                     ; so many are not free
        iret
.free:  call .size
        pushf
        call far [cs:old67]
        or ah, ah
        jnz .i
        push bx
        mov bx, [cs:want]
        sub [cs:eused], bx
        pop bx
        iret
.resize: call .size
        push bx
        sub bx, [cs:want]
        add bx, [cs:eused]
        cmp bx, [cs:ems]
        pop bx
        jg .no2
        push bx
        pushf
        call far [cs:old67]
        pop bx
        or ah, ah
        jnz .i
        push bx
        sub bx, [cs:want]
        add [cs:eused], bx
        pop bx
        iret
.no2:   mov ah, 88h
        iret
.size:  push ax
        push bx
        mov ah, 4ch
        pushf
        call far [cs:old67]
        or ah, ah
        jz .z
        xor bx, bx
.z:     mov [cs:want], bx
        pop bx
        pop ax
        ret
want    dw 0
big     db 0

; Names that begin with a dot are hidden files here: a search that does not ask for hidden files does not get them.
; Short names do not show the dot, so the long one is asked for; the folder of a search is kept with its DTA.
devname:                                ; CF: DS:DX is a printer or a serial port (all registers kept)
        cmp ah, 39h
        je .o
        pushad
        mov si, dx
.t:     mov di, si
.l:     lodsb
        cmp al, '\'
        je .t
        cmp al, '/'
        je .t
        cmp al, ':'
        jne .z
        cmp byte [si], 0
        jne .t
.z:     or al, al
        jnz .l
        mov eax, [di]                   ; the name behind the folder
        and eax, 0dfdfdfh
        cmp eax, 'PRN'
        je .three
        cmp eax, 'AUX'
        je .three
        cmp eax, 'LPT'
        je .four
        cmp eax, 'COM'
        jne .no
.four:  mov al, [di+3]
        sub al, '1'
        cmp al, 8
        ja .no
        inc di
.three: mov al, [di+3]
        or al, al
        jz .yes
        cmp al, '.'
        je .yes
        cmp al, ':'
        je .yes
.no:    popad
.o:     clc
        ret
.yes:   popad
        stc
        ret

SLOTS   equ 6
SLOT    equ 84                          ; DTA (0: none), folder of the search
find:
        test cl, 2
        jnz .plain
        pushf
        call far [cs:old21]
        jc fail
        pushad
        push ds
        push es
        push ds
        pop es                          ; ES:DX the pattern
        call slot                       ; CS:SI its place, or a new one
        push si
        add si, 4
        mov di, dx
        mov bx, dx                      ; BX behind the last \ or :
        mov cx, SLOT-4-14
.l:     mov al, [es:di]
        inc di
        or al, al
        jz .end
        cmp al, '\'
        je .cut
        cmp al, '/'
        je .cut
        cmp al, ':'
        jne .n
.cut:   mov bx, di
.n:     loop .l
        pop si
        mov dword [cs:si], 0            ; too long: no filter
        jmp .go
.end:   mov di, dx
.c:     cmp di, bx
        jae .z
        mov al, [es:di]
        mov [cs:si], al
        inc si
        inc di
        jmp .c
.z:     mov byte [cs:si], 0
        pop si
.go:    pop es
        pop ds
        popad
        jmp check
.plain: pushad                          ; hidden ones too: a kept place of this DTA is over
        push ds
        push es
        call slot
        mov dword [cs:si], 0
        pop es
        pop ds
        popad
old_:   jmp far [cs:old21]
findn:
        pushf
        call far [cs:old21]
        jc fail
check:                                  ; a file was found: is it a hidden one?
        pushad
        push ds
        push es
        call slot
        jc .no
        cmp byte [es:bx+1eh], '.'       ; the folder itself and the one above
        je .no
        test byte [es:bx+15h], 8
        jnz .no
        add si, 4
        push cs
        pop ds
        mov di, fname
.p:     lodsb
        mov [di], al
        inc di
        or al, al
        jnz .p
        dec di
        lea si, [bx+1eh]
.s:     mov al, [es:si]
        mov [di], al
        inc si
        inc di
        or al, al
        jnz .s
        push cs
        pop es
        mov si, fname
        mov di, lname
        mov cx, 8002h                   ; the long one
        mov ax, 7160h
        stc
        pushf
        call far [cs:old21]
        jc .no
        mov si, lname
        mov bx, si
.b:     lodsb
        cmp al, '\'
        jne .b1
        mov bx, si
.b1:    or al, al
        jnz .b
        cmp byte [bx], '.'
        jne .no
        pop es
        pop ds
        popad
        mov ah, 4fh
        jmp findn
.no:    pop es
        pop ds
        popad
        sti
        clc
        retf 2
fail:   sti
        stc
        retf 2

slot:                                   ; CS:SI the place of the DTA of now, ES:BX the DTA; CF: there was none, it has one now
        push eax
        mov ah, 2fh
        pushf
        call far [cs:old21]
        mov ax, es
        shl eax, 16
        mov ax, bx
        mov si, slots
.l:     cmp [cs:si], eax
        je .o
        add si, SLOT
        cmp si, slots + SLOTS*SLOT
        jb .l
        mov si, [cs:slotn]              ; the oldest goes
        add word [cs:slotn], SLOT
        cmp word [cs:slotn], slots + SLOTS*SLOT
        jb .k
        mov word [cs:slotn], slots
.k:     mov [cs:si], eax
        mov byte [cs:si+4], 0
        pop eax
        stc
        ret
.o:     pop eax
        clc
        ret

lfind:                                  ; the same with long names: ES:DI the answer, AX the search
        mov [cs:lattr], cl              ; CX is part of the answer
        pushf
        call far [cs:old21]
        jc fail
        push bx
        movzx bx, al
        test byte [cs:lattr], 2
        jnz .all
        or ah, ah
        jnz .all
        bts [cs:lmask], bx
        jmp .f
.all:   btr [cs:lmask], bx
        pop bx
        jmp good
.f:     mov bx, ax
.n:     call dotted
        jne .ok
        mov ax, 714fh
        pushf
        call far [cs:old21]
        jnc .n
        mov ax, 71a1h                   ; only hidden ones: as if there were none
        pushf
        call far [cs:old21]
        pop bx
        mov ax, 2
        jmp fail
.ok:    mov ax, bx
        pop bx
good:   sti
        clc
        retf 2
lfindn:
        pushf
        call far [cs:old21]
        jc fail
        or bh, bh
        jnz good
        push bx
        bt [cs:lmask], bx
        pop bx
        jnc good
        call dotted
        jne good
        mov ax, 714fh
        jmp lfindn
dotted:                                 ; ZF: the name in the answer ES:DI begins with a dot and is not . or ..
        cmp byte [es:di+2ch], '.'
        jne .o
        cmp byte [es:di+2dh], 0
        je .n
        cmp word [es:di+2dh], '.'
        je .n
        cmp ax, ax
        ret
.n:     or sp, sp
.o:     ret

slotn   dw slots
slots   times SLOTS*SLOT db 0
lmask   times 32 db 0
lattr   db 0
brksp   dw 0
running db 0                            ; the program runs
fname   times SLOT+14 db 0
lname   times 270 db 0

; CX characters at DS:DX to handle BX, in pieces of at most one line each
pieces:
        push si
        push cx
        push dx
        test cx, cx
        jz .end
.next:  mov word [cs:count], 0
        push ds
        mov ax, 40h
        mov ds, ax
        push bx
        movzx bx, byte [62h]
        add bx, bx
        mov al, [50h+bx]                ; column
        pop bx
        mov ah, [4ah]
        pop ds
        sub ah, al                      ; room in this line
        ja .r
        mov ah, 1
.r:     mov si, dx
        push cx
        push di
        xor di, di
.c:     lodsb
        inc di
        cmp al, 10
        je .cut
        cmp al, 9
        je .tab
        cmp al, 32
        jb .cut                         ; back, bell, return: on its own
        dec ah
        jz .cut
        loop .c
        jmp .cut
.tab:   cmp di, 1
        je .cut
        dec di                          ; a tab starts the next piece
        mov al, ' '
.cut:   mov si, di
        pop di
        pop cx                          ; SI characters now, AL the last one
        cmp si, 1
        je .g
        cmp ah, 0
        je .g                           ; the line is full
        cmp al, 10
        jne .w
.g:     push ax
        mov byte [cs:outer], 1
        mov byte [cs:given], 0
        call lastgoes
        mov byte [cs:outer], 0
        pop ax
.w:     push cx
        mov cx, si
        mov ah, 40h
        pushf
        call far [cs:old21]
        mov byte [cs:given], 0
        pop cx
        jc .end
        add dx, si
        sub cx, si
        ja .next
.end:   pop dx
        pop cx
        pop si
        ret

lastgoes:                               ; the piece ends the line (AH=0), is a line feed, or is one character AL
        cmp ah, 0
        jne goes
        pusha
        push ds
        mov bx, 40h
        mov ds, bx
        movzx bx, byte [62h]
        add bx, bx
        mov dx, [50h+bx]
        cmp dh, [84h]
        jb .no
        mov al, 1
        call leave_
.no:    pop ds
        popa
        ret

; ---------------------------------------------------------------- start
start:
        mov sp, stack_
        mov bx, stack_ + 15
        shr bx, 4
        mov ah, 4ah
        int 21h
        mov ax, p_env
        shr ax, 4
        mov bx, cs
        add ax, bx
        mov [envseg], ax
        mov ax, cs
        movzx eax, ax
        shl eax, 4
        add eax, box
        mov [linear], eax
        mov si, m1                      ; the sign, made here
        mov di, magic
        mov cx, 16
.m:     lodsb
        xor al, 5ah
        stosb
        loop .m
        mov word [state], 1
        mov cx, 18*20                   ; 20 seconds
.go:    cmp word [state], 2
        je .got
        sti
        hlt
        loop .go
        mov ax, 4cffh
        int 21h
.got:   mov dx, [drive]
        mov ah, 0eh
        int 21h
        mov dx, p_dir
        mov ax, 713bh
        stc
        int 21h
        jnc .dirok
        mov ah, 3bh
        mov dx, p_dir
        int 21h
.dirok:
        mov si, p_prog
        call short_
        mov si, work
        mov di, prog
        mov cx, 79
        rep movsb
        mov si, p_tail
        mov di, tail_
        movzx cx, byte [si]
        cmp cx, 126
        jbe .t
        mov cx, 126
.t:     inc cx
        rep movsb
        mov al, 13
        stosb
        mov si, p_in
        mov bx, 0
        mov ax, 3d00h
        call other
        mov si, p_out
        mov bx, 1
        mov ax, 3d02h
        call other
        mov si, p_err
        mov bx, 2
        mov ax, 3d02h
        call other
        ; an own screen: signs that no program writes (0) mean "as it was"
        cmp word [vlines], 43
        jb .l25
        ja .l50
        mov ax, 1201h                   ; 350 lines of the tube
        mov bl, 30h
        int 10h
        mov ax, 3
        int 10h
.l50:   mov ax, 1112h                   ; the 8x8 letters
        xor bl, bl
        int 10h
.l25:   mov ax, 40h
        mov es, ax
        mov ax, [es:60h]
        mov [shape], ax
        mov ax, 0b800h
        mov es, ax
        xor di, di
        mov ax, 0700h
        mov cx, 80*50
        rep stosw
        mov dx, [curset]
        mov bh, 0
        mov ah, 2
        int 10h
        push cs
        pop es
        mov ax, 3508h
        int 21h
        mov [old8], bx
        mov [old8+2], es
        mov ax, 3509h
        int 21h
        mov [old9], bx
        mov [old9+2], es
        mov ax, 3510h
        int 21h
        mov [old10], bx
        mov [old10+2], es
        mov ax, 3516h
        int 21h
        mov [old16], bx
        mov [old16+2], es
        mov ax, 3521h
        int 21h
        mov [old21], bx
        mov [old21+2], es
        mov ax, 3529h
        int 21h
        mov [old29], bx
        mov [old29+2], es
        mov ax, 3533h
        int 21h
        mov [old33], bx
        mov [old33+2], es
        push cs
        pop es
        mov dx, int10
        mov ax, 2510h
        int 21h
        mov dx, int16
        mov ax, 2516h
        int 21h
        mov dx, int29
        mov ax, 2529h
        int 21h
        mov dx, int28
        mov ax, 2528h
        int 21h
        mov ax, [old33]
        or ax, [old33+2]
        jz .nomouse
        mov dx, int33
        mov ax, 2533h
        int 21h
.nomouse:
        mov ax, 352fh
        int 21h
        mov [old2f], bx
        mov [old2f+2], es
        mov ax, 3567h
        int 21h
        mov [old67], bx
        mov [old67+2], es
        mov dx, int2f
        mov ax, 252fh
        int 21h
        cmp word [ems], 0
        je .noems
        mov ax, [old67]
        or ax, [old67+2]
        jz .noems
        push ds                         ; is it the EMS driver? it carries its name
        mov ds, [old67+2]
        cmp dword [10], 'EMMX'
        pop ds
        jne .noems
        mov [emmjmp+3], cs
        push ds
        mov ax, cs
        add ax, (emmhead - $$ + 100h) >> 4
        mov ds, ax
        mov dx, emmjmp - emmhead
        mov ax, 2567h
        int 21h
        pop ds
.noems:
        mov dx, int8
        mov ax, 2508h
        int 21h
        mov dx, int21
        mov ax, 2521h
        int 21h
        cmp word [envlen], 0
        jne .env
        mov word [envseg], 0
.env:   mov ax, [envseg]
        mov [execb], ax
        mov ax, cs
        mov [execb+4], ax
        mov [execb+8], ax
        mov [execb+12], ax
        push cs                         ; the two file blocks at 5C and 6C from the parameters, as COMMAND.COM fills them
        pop es
        mov si, tail_+1
        mov di, 5ch
        mov ax, 2901h
        int 21h
        mov di, 6ch
        mov ax, 2901h
        int 21h
        cmp word [conv], 0
        je .all
        mov ax, 5801h                   ; the rest is taken from the top
        mov bx, 2
        int 21h
        mov bx, 0ffffh
        mov ah, 48h
        int 21h                         ; BX: the largest block
        mov ax, [conv]
        shl ax, 6
        sub bx, ax
        jbe .few
        dec bx
        jz .few
        mov ah, 48h
        int 21h
.few:   mov ax, 5801h
        xor bx, bx
        int 21h
.all:   mov [savess], ss
        mov [savesp], sp
        push cs
        pop es
        mov word [0ah], gone            ; DOS ends this one too after Ctrl+C, right after the program: then it goes on there
        mov [0ch], cs
        mov dx, int23
        mov ax, 2523h
        int 21h
        mov dx, prog
        mov bx, execb
        cli                             ; no picture before DOS has read name and environment
        mov word [state], 3
        mov byte [running], 1
        mov ax, 4b00h
        int 21h
        cli
        mov ss, [cs:savess]
        mov sp, [cs:savesp]
        mov byte [cs:running], 0
        sti
        push cs
        pop ds
        push cs
        pop es
        jc .bad
        mov ah, 4dh
        int 21h
        cmp byte [brk], 2
        jne .rc
        mov ah, 1
.rc:    mov [rc], ax
        call shot
        mov word [state], 4
        jmp .end
.bad:   mov [rc], ax
        mov word [state], 5
.end:   mov cx, 18*30                   ; dosview.c ends the machine
.w:     sti
        hlt
        loop .w
        lds dx, [cs:old21]
        mov ax, 2521h
        int 21h
        mov ax, 4c00h
        int 21h

gone:   cli
        push cs
        pop ss
        mov sp, stack_
        push cs
        pop ds
        sti
        mov word [rc], 100h
        call shot
        mov word [state], 4
        jmp start.end

short_:                                 ; long name at SI -> short one in work
        mov di, work
        mov cx, 8001h
        mov ax, 7160h
        stc
        int 21h
        jnc .ok
        mov di, work                    ; no such function: as it is
        mov cx, 128
        rep movsb
.ok:    push cs
        pop es
        ret

other:                                  ; the file SI, opened as AX says, in place of handle BX
        cmp byte [si], 0
        je .o
        cmp byte [si], '='              ; errors go where the output goes
        jne .f
        mov cx, 2
        mov bx, 1
        mov ah, 46h
        int 21h
        ret
.f:     push ax
        push bx
        call short_
        pop bx
        pop ax
        mov dx, work
        int 21h
        jc .o
        cmp ax, bx
        je .o
        mov cx, bx
        mov bx, ax
        mov ah, 46h
        int 21h
        mov ah, 3eh
        int 21h
.o:     ret

m1:     db 'M'^5ah,'2'^5ah,'K'^5ah,'v'^5ah,'d'^5ah,'m'^5ah,0f0h^5ah,0fh^5ah,'b'^5ah,'o'^5ah,'x'^5ah,'1'^5ah,81h^5ah,17h^5ah,99h^5ah,3ch^5ah

        align 16, db 0
screen:                                 ; the buffers lie behind the file
ring    equ screen + 160*ROWS_MAX
top     equ ring + 160*RING
stack_  equ top + 1024

; until the program starts, these lie where the picture is later; dosview.c writes them
p_dir   equ screen                      ; folder, long name without the drive
p_prog  equ screen + 512                ; program, long name with the drive
p_in    equ screen + 1024               ; files instead of keyboard, screen and errors, or empty
p_out   equ screen + 1536
p_err   equ screen + 2048
p_tail  equ screen + 2560               ; length, characters
work    equ screen + 3072
p_env   equ screen + 3584               ; the environment, up to the end of the ring
