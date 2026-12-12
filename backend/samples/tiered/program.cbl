       IDENTIFICATION DIVISION.
       PROGRAM-ID. TIERINT.
      * Synthetic sample: monthly interest by balance slab. Each slab's
      * interest is kept to 4 decimals before the rounded total.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-ACCOUNT   PIC X(7).
           05 IN-BALANCE   PIC 9(7)V99.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-SLAB1        PIC 9(7)V99.
       01  WS-SLAB2        PIC 9(7)V99.
       01  WS-SLAB3        PIC 9(7)V99.
       01  WS-I1           PIC 9(5)V9(4).
       01  WS-I2           PIC 9(5)V9(4).
       01  WS-I3           PIC 9(5)V9(4).
       01  WS-TOTAL        PIC 9(5)V99.
       01  WS-OUT          PIC $$$,$$9.99.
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
           MOVE 0 TO WS-SLAB1 WS-SLAB2 WS-SLAB3
           IF IN-BALANCE > 10000
               MOVE 10000 TO WS-SLAB1
               IF IN-BALANCE > 100000
                   MOVE 90000 TO WS-SLAB2
                   COMPUTE WS-SLAB3 = IN-BALANCE - 100000
               ELSE
                   COMPUTE WS-SLAB2 = IN-BALANCE - 10000
               END-IF
           ELSE
               MOVE IN-BALANCE TO WS-SLAB1
           END-IF
           COMPUTE WS-I1 = WS-SLAB1 * 0.0275 / 12
           COMPUTE WS-I2 = WS-SLAB2 * 0.0310 / 12
           COMPUTE WS-I3 = WS-SLAB3 * 0.0340 / 12
           COMPUTE WS-TOTAL ROUNDED = WS-I1 + WS-I2 + WS-I3
           MOVE WS-TOTAL TO WS-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";INTEREST=" WS-OUT.
