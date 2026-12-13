       IDENTIFICATION DIVISION.
       PROGRAM-ID. EMICALC.
      * Synthetic sample: reducing-balance loan EMI. The growth factor
      * (1 + r) to the power n is built one month at a time and is
      * truncated to 8 decimals at every step. A term of 0 means 1.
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
           05 IN-RATE      PIC 99V99.
           05 IN-MONTHS    PIC 9(3).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-MONTHS       PIC 9(3).
       01  WS-R            PIC 9V9(8).
       01  WS-F            PIC 9(4)V9(8).
       01  WS-EMI          PIC 9(7)V99.
       01  WS-TOTAL        PIC 9(9)V99.
       01  WS-INT          PIC S9(9)V99.
       01  WS-EMI-OUT      PIC Z(6)9.99.
       01  WS-TOTAL-OUT    PIC Z(8)9.99.
       01  WS-INT-OUT      PIC -(9)9.99.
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
           MOVE IN-MONTHS TO WS-MONTHS
           IF WS-MONTHS = 0
               MOVE 1 TO WS-MONTHS
           END-IF
           IF IN-RATE = 0
               COMPUTE WS-EMI ROUNDED = IN-PRINCIPAL / WS-MONTHS
           ELSE
               COMPUTE WS-R = IN-RATE / 1200
               MOVE 1 TO WS-F
               PERFORM WS-MONTHS TIMES
                   COMPUTE WS-F = WS-F * (1 + WS-R)
               END-PERFORM
               COMPUTE WS-EMI ROUNDED =
                   IN-PRINCIPAL * WS-R * WS-F / (WS-F - 1)
           END-IF
           COMPUTE WS-TOTAL = WS-EMI * WS-MONTHS
           COMPUTE WS-INT = WS-TOTAL - IN-PRINCIPAL
           MOVE WS-EMI TO WS-EMI-OUT
           MOVE WS-TOTAL TO WS-TOTAL-OUT
           MOVE WS-INT TO WS-INT-OUT
           DISPLAY "LOAN=" IN-LOAN ";EMI=" WS-EMI-OUT
               ";TOTAL=" WS-TOTAL-OUT ";INTEREST=" WS-INT-OUT.
