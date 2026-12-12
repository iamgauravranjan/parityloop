       IDENTIFICATION DIVISION.
       PROGRAM-ID. ODFEE.
      * Synthetic sample: overdraft fee by account tier, capped at 75.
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
           05 IN-BALANCE   PIC S9(7)V99 SIGN LEADING SEPARATE.
           05 IN-TIER      PIC X.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-OVERDRAFT    PIC 9(7)V99.
       01  WS-FEE          PIC 9(5)V99.
       01  WS-NEWBAL       PIC S9(7)V99.
       01  WS-FEE-OUT      PIC Z(4)9.99.
       01  WS-BAL-OUT      PIC -(7)9.99.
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
           MOVE 0 TO WS-FEE
           IF IN-BALANCE < 0
               COMPUTE WS-OVERDRAFT = 0 - IN-BALANCE
               EVALUATE IN-TIER
                   WHEN "B"
                       COMPUTE WS-FEE ROUNDED =
                           25 + WS-OVERDRAFT * 0.015
                   WHEN "P"
                       IF WS-OVERDRAFT > 500
                           MOVE 10 TO WS-FEE
                       END-IF
                   WHEN OTHER
                       MOVE 35 TO WS-FEE
               END-EVALUATE
               IF WS-FEE > 75
                   MOVE 75 TO WS-FEE
               END-IF
           END-IF
           COMPUTE WS-NEWBAL = IN-BALANCE - WS-FEE
           MOVE WS-FEE TO WS-FEE-OUT
           MOVE WS-NEWBAL TO WS-BAL-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";FEE=" WS-FEE-OUT
               ";BALANCE=" WS-BAL-OUT.
