       IDENTIFICATION DIVISION.
       PROGRAM-ID. PREPAY.
      * Synthetic. Loan prepayment charge from a rate table held in a
      * REDEFINES, with a signed adjustment (sign over the last digit).
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT PRE-FILE ASSIGN TO "PREPAY.TXT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS.
       DATA DIVISION.
       FILE SECTION.
       FD  PRE-FILE.
       01  PRE-REC.
           05 PR-LOAN       PIC X(8).
           05 PR-TYPE       PIC X.
           05 PR-MONTHS     PIC 9(3).
           05 PR-AMOUNT     PIC 9(8)V99.
           05 PR-ADJUST     PIC S9(5)V99.
       WORKING-STORAGE SECTION.
       01  WS-FS            PIC XX.
       01  WS-MORE          PIC X VALUE "Y".
           88 NO-MORE       VALUE "N".
      * months up to / charge percent
       01  WS-TABLE-VALUES.
           05 FILLER        PIC X(7) VALUE "0120500".
           05 FILLER        PIC X(7) VALUE "0240375".
           05 FILLER        PIC X(7) VALUE "0360250".
           05 FILLER        PIC X(7) VALUE "0600125".
           05 FILLER        PIC X(7) VALUE "9990000".
       01  WS-TABLE REDEFINES WS-TABLE-VALUES.
           05 WS-SLAB OCCURS 5 TIMES INDEXED BY SX.
              10 SL-UPTO    PIC 9(3).
              10 SL-PCT     PIC 9(2)V99.
       01  WS-CHARGE        PIC S9(7)V99.
       01  WS-GST           PIC S9(6)V99.
       01  WS-TOTAL         PIC S9(7)V99.
       01  WS-CHARGE-OUT    PIC -(7)9.99.
       01  WS-TOTAL-OUT     PIC Z(6)9.99CR.
       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT PRE-FILE
           PERFORM UNTIL NO-MORE
               READ PRE-FILE
                   AT END SET NO-MORE TO TRUE
                   NOT AT END PERFORM 1000-CHARGE
               END-READ
           END-PERFORM
           CLOSE PRE-FILE
           GOBACK.
       1000-CHARGE.
           MOVE ZERO TO WS-CHARGE
           IF PR-TYPE NOT = "F"
               SET SX TO 1
               SEARCH WS-SLAB
                   WHEN PR-MONTHS <= SL-UPTO (SX)
                       COMPUTE WS-CHARGE ROUNDED =
                           PR-AMOUNT * SL-PCT (SX) / 100
               END-SEARCH
           END-IF
           ADD PR-ADJUST TO WS-CHARGE
           IF WS-CHARGE > 0
               COMPUTE WS-GST = WS-CHARGE * 18 / 100
           ELSE
               MOVE 0 TO WS-GST
           END-IF
           ADD WS-CHARGE WS-GST GIVING WS-TOTAL
           MOVE WS-CHARGE TO WS-CHARGE-OUT
           MOVE WS-TOTAL TO WS-TOTAL-OUT
           DISPLAY "LOAN=" PR-LOAN ";CHARGE=" WS-CHARGE-OUT
               ";GST=" WS-GST ";TOTAL=" WS-TOTAL-OUT.
