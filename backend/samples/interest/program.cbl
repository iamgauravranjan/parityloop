       IDENTIFICATION DIVISION.
       PROGRAM-ID. INTCALC.
      * Synthetic sample: monthly interest on a savings balance.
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
           05 IN-RATE      PIC 9V9999.
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-INTEREST     PIC S9(7)V99.
       01  WS-INT-OUT      PIC -9(7).99.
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
           COMPUTE WS-INTEREST ROUNDED = IN-BALANCE * IN-RATE / 12
           MOVE WS-INTEREST TO WS-INT-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";INTEREST=" WS-INT-OUT.
