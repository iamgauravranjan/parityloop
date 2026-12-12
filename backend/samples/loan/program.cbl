       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOANEMI.
      * Synthetic sample: flat-rate loan instalments; the last one
      * absorbs the rounding. A term of 0 months is treated as 1.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-LOAN      PIC X(7).
           05 IN-PRINCIPAL PIC 9(7)V99.
           05 IN-RATE      PIC 9V9999.
           05 IN-TERM      PIC 9(3).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-TERM         PIC 9(3).
       01  WS-INTEREST     PIC 9(7)V99.
       01  WS-TOTAL        PIC 9(8)V99.
       01  WS-INSTAL       PIC 9(7)V99.
       01  WS-LAST         PIC S9(7)V99.
       01  WS-INSTAL-OUT   PIC Z(6)9.99.
       01  WS-LAST-OUT     PIC -(7)9.99.
       01  WS-INT-OUT      PIC Z(6)9.99.
       PROCEDURE DIVISION.
           OPEN INPUT IN-FILE
           PERFORM UNTIL WS-EOF = "Y"
               READ IN-FILE
                   AT END MOVE "Y" TO WS-EOF
                   NOT AT END PERFORM CALC-ONE
               END-READ
           END-PERFORM
           CLOSE IN-FILE
           STOP RUN.
       CALC-ONE.
           MOVE IN-TERM TO WS-TERM
           IF WS-TERM = 0
               MOVE 1 TO WS-TERM
           END-IF
           COMPUTE WS-INTEREST = IN-PRINCIPAL * IN-RATE * WS-TERM / 12
           COMPUTE WS-TOTAL = IN-PRINCIPAL + WS-INTEREST
           COMPUTE WS-INSTAL ROUNDED = WS-TOTAL / WS-TERM
           COMPUTE WS-LAST = WS-TOTAL - WS-INSTAL * (WS-TERM - 1)
           MOVE WS-INSTAL TO WS-INSTAL-OUT
           MOVE WS-LAST TO WS-LAST-OUT
           MOVE WS-INTEREST TO WS-INT-OUT
           DISPLAY "LOAN=" IN-LOAN ";INSTALMENT=" WS-INSTAL-OUT
               ";LAST=" WS-LAST-OUT ";INTEREST=" WS-INT-OUT.
