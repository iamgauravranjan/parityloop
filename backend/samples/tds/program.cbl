       IDENTIFICATION DIVISION.
       PROGRAM-ID. TDSINT.
      * Synthetic sample: quarterly FD interest with TDS. TDS applies
      * above 10,000 a quarter (12,500 for seniors) at 10 percent
      * with PAN, 20 percent without, then rounds to the nearest rupee.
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
           05 IN-DEPOSIT   PIC 9(7)V99.
           05 IN-RATE      PIC 9V9999.
           05 IN-SENIOR    PIC X.
           05 IN-PAN       PIC X.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-INT          PIC 9(7)V99.
       01  WS-LIMIT        PIC 9(5).
       01  WS-PCT          PIC 99.
       01  WS-TDS          PIC 9(7)V99.
       01  WS-TDS-R        PIC 9(7).
       01  WS-NET          PIC 9(7)V99.
       01  WS-INT-OUT      PIC Z(6)9.99.
       01  WS-TDS-OUT      PIC Z(6)9.
       01  WS-NET-OUT      PIC Z(6)9.99.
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
           COMPUTE WS-INT ROUNDED = IN-DEPOSIT * IN-RATE / 4
           MOVE 10000 TO WS-LIMIT
           IF IN-SENIOR = "Y"
               MOVE 12500 TO WS-LIMIT
           END-IF
           MOVE 20 TO WS-PCT
           IF IN-PAN = "Y"
               MOVE 10 TO WS-PCT
           END-IF
           MOVE 0 TO WS-TDS WS-TDS-R
           IF WS-INT > WS-LIMIT
               COMPUTE WS-TDS ROUNDED = WS-INT * WS-PCT / 100
               COMPUTE WS-TDS-R ROUNDED = WS-TDS
           END-IF
           COMPUTE WS-NET = WS-INT - WS-TDS-R
           MOVE WS-INT TO WS-INT-OUT
           MOVE WS-TDS-R TO WS-TDS-OUT
           MOVE WS-NET TO WS-NET-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";INTEREST=" WS-INT-OUT
               ";TDS=" WS-TDS-OUT ";NET=" WS-NET-OUT.
