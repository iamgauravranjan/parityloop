       IDENTIFICATION DIVISION.
       PROGRAM-ID. FDPENAL.
      * Synthetic sample: fixed deposit payout with a 25% penalty on the
      * interest when withdrawn before the term ends.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-DEPOSIT   PIC X(7).
           05 IN-AMOUNT    PIC 9(7)V99.
           05 IN-RATE      PIC 9V9999.
           05 IN-DAYS      PIC 9(4).
           05 IN-TERM      PIC 9(4).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-EARNED       PIC 9(7)V99.
       01  WS-PENALTY      PIC 9(7)V99.
       01  WS-PAYOUT       PIC 9(8)V99.
       01  WS-MONTHS       PIC 9(3).
       01  WS-LEFT         PIC 9(2).
       01  WS-EARNED-OUT   PIC Z(6)9.99.
       01  WS-PEN-OUT      PIC Z(6)9.99.
       01  WS-PAY-OUT      PIC Z(7)9.99.
       01  WS-MONTHS-OUT   PIC ZZ9.
       01  WS-LEFT-OUT     PIC Z9.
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
           COMPUTE WS-EARNED = IN-AMOUNT * IN-RATE * IN-DAYS / 365
           MOVE 0 TO WS-PENALTY
           IF IN-DAYS < IN-TERM
               DIVIDE WS-EARNED BY 4 GIVING WS-PENALTY ROUNDED
           END-IF
           COMPUTE WS-PAYOUT = IN-AMOUNT + WS-EARNED - WS-PENALTY
           DIVIDE IN-DAYS BY 30 GIVING WS-MONTHS REMAINDER WS-LEFT
           MOVE WS-EARNED TO WS-EARNED-OUT
           MOVE WS-PENALTY TO WS-PEN-OUT
           MOVE WS-PAYOUT TO WS-PAY-OUT
           MOVE WS-MONTHS TO WS-MONTHS-OUT
           MOVE WS-LEFT TO WS-LEFT-OUT
           DISPLAY "DEPOSIT=" IN-DEPOSIT ";EARNED=" WS-EARNED-OUT
               ";PENALTY=" WS-PEN-OUT ";PAYOUT=" WS-PAY-OUT
               ";MONTHS=" WS-MONTHS-OUT ";DAYS=" WS-LEFT-OUT.
