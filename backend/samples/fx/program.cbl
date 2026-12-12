       IDENTIFICATION DIVISION.
       PROGRAM-ID. FXFEE.
      * Synthetic sample: currency conversion with a percentage fee
      * (minimum 1.00) and an overflow check on the converted amount.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-TXN       PIC X(7).
           05 IN-AMOUNT    PIC 9(7)V99.
           05 IN-RATE      PIC 9(3)V9(6).
           05 IN-FEE-PCT   PIC 9V999.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-STATUS       PIC X(8).
       01  WS-CONVERTED    PIC 9(7)V99.
       01  WS-FEE          PIC 9(5)V99.
       01  WS-NET          PIC S9(7)V99.
       01  WS-CONV-OUT     PIC Z(6)9.99.
       01  WS-FEE-OUT      PIC Z(4)9.99.
       01  WS-NET-OUT      PIC -(7)9.99.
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
           MOVE "OK" TO WS-STATUS
           COMPUTE WS-CONVERTED ROUNDED = IN-AMOUNT * IN-RATE
               ON SIZE ERROR
                   MOVE "OVERFLOW" TO WS-STATUS
                   MOVE 0 TO WS-CONVERTED
           END-COMPUTE
           COMPUTE WS-FEE ROUNDED = WS-CONVERTED * IN-FEE-PCT / 100
           IF WS-FEE < 1 AND WS-CONVERTED > 0
               MOVE 1 TO WS-FEE
           END-IF
           COMPUTE WS-NET = WS-CONVERTED - WS-FEE
           MOVE WS-CONVERTED TO WS-CONV-OUT
           MOVE WS-FEE TO WS-FEE-OUT
           MOVE WS-NET TO WS-NET-OUT
           DISPLAY "TXN=" IN-TXN ";STATUS=" WS-STATUS
               ";CONVERTED=" WS-CONV-OUT ";FEE=" WS-FEE-OUT
               ";NET=" WS-NET-OUT.
