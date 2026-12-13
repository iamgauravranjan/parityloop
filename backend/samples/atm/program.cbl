       IDENTIFICATION DIVISION.
       PROGRAM-ID. ATMFEE.
      * Synthetic sample: ATM withdrawal charges. 5 free withdrawals a
      * month at our ATMs; at other banks 3 free in metro, 5 elsewhere.
      * Then 23.00 each plus 18 percent GST; a declined one costs 25.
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
           05 IN-AMOUNT    PIC 9(5)V99.
           05 IN-COUNT     PIC 9(2).
           05 IN-OTHER     PIC X.
           05 IN-METRO     PIC X.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-FREE         PIC 9.
       01  WS-FEE          PIC 9(3)V99.
       01  WS-GST          PIC 9(3)V99.
       01  WS-NEW          PIC S9(7)V99.
       01  WS-STATUS       PIC X(8).
       01  WS-FEE-OUT      PIC Z(2)9.99.
       01  WS-GST-OUT      PIC Z(2)9.99.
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
           MOVE 5 TO WS-FREE
           IF IN-OTHER = "Y" AND IN-METRO = "Y"
               MOVE 3 TO WS-FREE
           END-IF
           MOVE 0 TO WS-FEE
           IF IN-AMOUNT > IN-BALANCE
               MOVE "DECLINED" TO WS-STATUS
               MOVE 25 TO WS-FEE
               COMPUTE WS-GST ROUNDED = WS-FEE * 18 / 100
               COMPUTE WS-NEW = IN-BALANCE - WS-FEE - WS-GST
           ELSE
               MOVE "PAID" TO WS-STATUS
               IF IN-COUNT > WS-FREE
                   MOVE 23 TO WS-FEE
               END-IF
               COMPUTE WS-GST ROUNDED = WS-FEE * 18 / 100
               COMPUTE WS-NEW =
                   IN-BALANCE - IN-AMOUNT - WS-FEE - WS-GST
           END-IF
           MOVE WS-FEE TO WS-FEE-OUT
           MOVE WS-GST TO WS-GST-OUT
           MOVE WS-NEW TO WS-NEW-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";STATUS=" WS-STATUS
               ";FEE=" WS-FEE-OUT ";GST=" WS-GST-OUT
               ";BALANCE=" WS-NEW-OUT.
