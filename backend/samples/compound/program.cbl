       IDENTIFICATION DIVISION.
       PROGRAM-ID. CMPDINT.
      * Synthetic sample: monthly compound interest, rounded monthly.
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
           05 IN-PRINCIPAL PIC 9(7)V99.
           05 IN-RATE      PIC 9V9999.
           05 IN-MONTHS    PIC 9(3).
       WORKING-STORAGE SECTION.
       01  WS-EOF          PIC X VALUE "N".
       01  WS-BAL          PIC S9(9)V99.
       01  WS-INT          PIC S9(7)V99.
       01  WS-TOTAL        PIC S9(9)V99.
       01  WS-M            PIC 9(4).
       01  WS-BAL-OUT      PIC Z(8)9.99.
       01  WS-TOT-OUT      PIC Z(8)9.99.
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
           MOVE IN-PRINCIPAL TO WS-BAL
           MOVE 0 TO WS-TOTAL
           PERFORM VARYING WS-M FROM 1 BY 1 UNTIL WS-M > IN-MONTHS
               COMPUTE WS-INT ROUNDED = WS-BAL * IN-RATE / 12
               ADD WS-INT TO WS-BAL
               ADD WS-INT TO WS-TOTAL
           END-PERFORM
           MOVE WS-BAL TO WS-BAL-OUT
           MOVE WS-TOTAL TO WS-TOT-OUT
           DISPLAY "ACCOUNT=" IN-ACCOUNT ";BALANCE=" WS-BAL-OUT
               ";INTEREST=" WS-TOT-OUT.
