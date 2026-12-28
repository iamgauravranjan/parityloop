       IDENTIFICATION DIVISION.
       PROGRAM-ID. SWEEP.
      * Synthetic. Running balance per account with a penalty for going
      * overdrawn. State is carried from one record to the next.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TXN-FILE ASSIGN TO "TXNFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  TXN-FILE.
       01  TXN-REC.
           05 TX-ACCOUNT    PIC X(6).
           05 TX-DAY        PIC 99.
           05 TX-KIND       PIC X.
           05 TX-AMOUNT     PIC 9(6)V99.
       WORKING-STORAGE SECTION.
       01  WS-FLAGS.
           05 WS-EOF        PIC X VALUE "N".
              88 AT-EOF     VALUE "Y".
       01  WS-LAST-ACCOUNT  PIC X(6) VALUE SPACES.
       01  WS-LAST-DAY      PIC 99 VALUE 0.
       01  WS-BALANCE       PIC S9(7)V99 VALUE 0.
       01  WS-DAYS          PIC S99 COMP.
       01  WS-INTEREST      PIC S9(5)V9(4).
       01  WS-ACCRUED       PIC S9(5)V9(4) VALUE 0.
       01  WS-ACC-OUT       PIC S9(5)V99.
       01  WS-BAL-OUT       PIC -(7)9.99.
       01  WS-NOTE          PIC X(9).
       PROCEDURE DIVISION.
       MAIN.
           OPEN INPUT TXN-FILE
           PERFORM UNTIL AT-EOF
               READ TXN-FILE
                   AT END SET AT-EOF TO TRUE
                   NOT AT END PERFORM POST-ONE
               END-READ
           END-PERFORM
           CLOSE TXN-FILE
           STOP RUN.
       POST-ONE.
           IF TX-ACCOUNT NOT = WS-LAST-ACCOUNT
               MOVE TX-ACCOUNT TO WS-LAST-ACCOUNT
               MOVE TX-DAY TO WS-LAST-DAY
               MOVE 0 TO WS-BALANCE WS-ACCRUED
           END-IF
           SUBTRACT WS-LAST-DAY FROM TX-DAY GIVING WS-DAYS
      * 3.5% a year when in credit, 18% when overdrawn, truncated
           IF WS-BALANCE >= 0
               COMPUTE WS-INTEREST =
                   WS-BALANCE * 0.035 * WS-DAYS / 365
           ELSE
               COMPUTE WS-INTEREST =
                   WS-BALANCE * 0.18 * WS-DAYS / 365
           END-IF
           ADD WS-INTEREST TO WS-ACCRUED
           MOVE TX-DAY TO WS-LAST-DAY
           MOVE "OK" TO WS-NOTE
           EVALUATE TX-KIND
               WHEN "C"
                   ADD TX-AMOUNT TO WS-BALANCE
               WHEN "D"
                   SUBTRACT TX-AMOUNT FROM WS-BALANCE
                   IF WS-BALANCE < 0
                       MOVE "OVERDRAWN" TO WS-NOTE
                   END-IF
               WHEN OTHER
                   MOVE "IGNORED" TO WS-NOTE
           END-EVALUATE
           COMPUTE WS-ACC-OUT ROUNDED = WS-ACCRUED
           MOVE WS-BALANCE TO WS-BAL-OUT
           DISPLAY "ACCOUNT=" TX-ACCOUNT ";DAY=" TX-DAY
               ";BALANCE=" WS-BAL-OUT ";ACCRUED=" WS-ACC-OUT
               ";NOTE=" WS-NOTE.
