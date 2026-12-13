       IDENTIFICATION DIVISION.
       PROGRAM-ID. CHQBOUNCE.
      * Synthetic sample: returned cheque charges. Insufficient funds
      * costs 0.25 percent of the cheque (350 to 750, plus 250 from the
      * third return this year); a signature mismatch costs 150.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-CHEQUE    PIC X(7).
           05 IN-AMOUNT    PIC 9(7)V99.
           05 IN-BALANCE   PIC 9(7)V99.
           05 IN-REASON    PIC X.
           05 IN-RETURNS   PIC 9(2).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-PEN          PIC 9(4)V99.
       01  WS-GST          PIC 9(4)V99.
       01  WS-NEW          PIC S9(7)V99.
       01  WS-PEN-OUT      PIC Z(3)9.99.
       01  WS-GST-OUT      PIC Z(3)9.99.
       01  WS-NEW-OUT      PIC -(7)9.99.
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
           EVALUATE IN-REASON
               WHEN "F"
                   COMPUTE WS-PEN ROUNDED = IN-AMOUNT * 25 / 10000
                   IF WS-PEN < 350
                       MOVE 350 TO WS-PEN
                   END-IF
                   IF WS-PEN > 750
                       MOVE 750 TO WS-PEN
                   END-IF
                   IF IN-RETURNS >= 2
                       ADD 250 TO WS-PEN
                   END-IF
               WHEN "S"
                   MOVE 150 TO WS-PEN
               WHEN OTHER
                   MOVE 0 TO WS-PEN
           END-EVALUATE
           COMPUTE WS-GST ROUNDED = WS-PEN * 18 / 100
           COMPUTE WS-NEW = IN-BALANCE - WS-PEN - WS-GST
           MOVE WS-PEN TO WS-PEN-OUT
           MOVE WS-GST TO WS-GST-OUT
           MOVE WS-NEW TO WS-NEW-OUT
           DISPLAY "CHEQUE=" IN-CHEQUE ";PENALTY=" WS-PEN-OUT
               ";GST=" WS-GST-OUT ";BALANCE=" WS-NEW-OUT.
