       IDENTIFICATION DIVISION.
       PROGRAM-ID. CCMINDUE.
      * Synthetic sample: credit card minimum amount due (5 percent,
      * at least 200, never more than the outstanding) and a slab-based
      * late fee with 18 percent GST when the minimum was not paid.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-CARD      PIC X(7).
           05 IN-OUTSTAND  PIC S9(7)V99 SIGN LEADING SEPARATE.
           05 IN-PAID      PIC 9(7)V99.
           05 IN-DAYS-LATE PIC 9(3).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-MIN-DUE      PIC 9(7)V99.
       01  WS-FEE          PIC 9(4)V99.
       01  WS-GST          PIC 9(4)V99.
       01  WS-MIN-OUT      PIC Z(6)9.99.
       01  WS-FEE-OUT      PIC Z(3)9.99.
       01  WS-GST-OUT      PIC Z(3)9.99.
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
           MOVE 0 TO WS-MIN-DUE WS-FEE WS-GST
           IF IN-OUTSTAND > 0
               COMPUTE WS-MIN-DUE ROUNDED = IN-OUTSTAND * 5 / 100
               IF WS-MIN-DUE < 200
                   MOVE 200 TO WS-MIN-DUE
               END-IF
               IF WS-MIN-DUE > IN-OUTSTAND
                   MOVE IN-OUTSTAND TO WS-MIN-DUE
               END-IF
               IF IN-DAYS-LATE > 0 AND IN-PAID < WS-MIN-DUE
                   EVALUATE TRUE
                       WHEN IN-OUTSTAND <= 500
                           MOVE 0 TO WS-FEE
                       WHEN IN-OUTSTAND <= 5000
                           MOVE 500 TO WS-FEE
                       WHEN IN-OUTSTAND <= 10000
                           MOVE 750 TO WS-FEE
                       WHEN IN-OUTSTAND <= 25000
                           MOVE 950 TO WS-FEE
                       WHEN OTHER
                           MOVE 1100 TO WS-FEE
                   END-EVALUATE
                   COMPUTE WS-GST ROUNDED = WS-FEE * 18 / 100
               END-IF
           END-IF
           MOVE WS-MIN-DUE TO WS-MIN-OUT
           MOVE WS-FEE TO WS-FEE-OUT
           MOVE WS-GST TO WS-GST-OUT
           DISPLAY "CARD=" IN-CARD ";MIN-DUE=" WS-MIN-OUT
               ";LATE-FEE=" WS-FEE-OUT ";GST=" WS-GST-OUT.
