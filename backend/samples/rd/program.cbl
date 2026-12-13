       IDENTIFICATION DIVISION.
       PROGRAM-ID. RDMATURE.
      * Synthetic sample: recurring deposit maturity. Interest is added
      * every quarter, rounded to the paisa. A broken last quarter earns
      * simple interest for its months, truncated (no ROUNDED).
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05 IN-RD        PIC X(7).
           05 IN-INSTAL    PIC 9(5)V99.
           05 IN-RATE      PIC 99V99.
           05 IN-MONTHS    PIC 9(3).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-BAL          PIC 9(9)V99.
       01  WS-DEP          PIC 9(9)V99.
       01  WS-INT          PIC 9(9)V99.
       01  WS-Q-INT        PIC 9(7)V99.
       01  WS-Q            PIC 9.
       01  WS-DEP-OUT      PIC Z(8)9.99.
       01  WS-INT-OUT      PIC Z(8)9.99.
       01  WS-BAL-OUT      PIC Z(8)9.99.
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
           MOVE 0 TO WS-BAL WS-DEP WS-INT WS-Q
           PERFORM IN-MONTHS TIMES
               ADD IN-INSTAL TO WS-BAL
               ADD IN-INSTAL TO WS-DEP
               ADD 1 TO WS-Q
               IF WS-Q = 3
                   COMPUTE WS-Q-INT ROUNDED = WS-BAL * IN-RATE / 400
                   ADD WS-Q-INT TO WS-BAL
                   ADD WS-Q-INT TO WS-INT
                   MOVE 0 TO WS-Q
               END-IF
           END-PERFORM
           IF WS-Q > 0
               COMPUTE WS-Q-INT = WS-BAL * IN-RATE * WS-Q / 1200
               ADD WS-Q-INT TO WS-BAL
               ADD WS-Q-INT TO WS-INT
           END-IF
           MOVE WS-DEP TO WS-DEP-OUT
           MOVE WS-INT TO WS-INT-OUT
           MOVE WS-BAL TO WS-BAL-OUT
           DISPLAY "RD=" IN-RD ";DEPOSITED=" WS-DEP-OUT
               ";INTEREST=" WS-INT-OUT ";MATURITY=" WS-BAL-OUT.
