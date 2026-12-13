       IDENTIFICATION DIVISION.
       PROGRAM-ID. MINBAL.
      * Synthetic sample: savings minimum-balance charge. 6 percent of
      * the shortfall against the average monthly balance, capped by
      * area (metro, urban, rural), plus 18 percent GST.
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
           05 IN-AMB       PIC 9(7)V99.
           05 IN-AREA      PIC X.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-REQ          PIC 9(5).
       01  WS-CAP          PIC 9(3).
       01  WS-SHORT        PIC 9(5)V99.
       01  WS-FEE          PIC 9(3)V99.
       01  WS-GST          PIC 9(3)V99.
       01  WS-SHORT-OUT    PIC Z(4)9.99.
       01  WS-FEE-OUT      PIC Z(2)9.99.
       01  WS-GST-OUT      PIC Z(2)9.99.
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
           EVALUATE IN-AREA
               WHEN "M"
                   MOVE 10000 TO WS-REQ
                   MOVE 600 TO WS-CAP
               WHEN "U"
                   MOVE 5000 TO WS-REQ
                   MOVE 300 TO WS-CAP
               WHEN OTHER
                   MOVE 1000 TO WS-REQ
                   MOVE 150 TO WS-CAP
           END-EVALUATE
           MOVE 0 TO WS-SHORT WS-FEE WS-GST
           IF IN-AMB < WS-REQ
               COMPUTE WS-SHORT = WS-REQ - IN-AMB
               COMPUTE WS-FEE ROUNDED = WS-SHORT * 6 / 100
               IF WS-FEE > WS-CAP
                   MOVE WS-CAP TO WS-FEE
               END-IF
               COMPUTE WS-GST ROUNDED = WS-FEE * 18 / 100
           END-IF
           MOVE WS-SHORT TO WS-SHORT-OUT
           MOVE WS-FEE TO WS-FEE-OUT
           MOVE WS-GST TO WS-GST-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";SHORTFALL=" WS-SHORT-OUT
               ";FEE=" WS-FEE-OUT ";GST=" WS-GST-OUT.
