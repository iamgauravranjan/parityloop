       IDENTIFICATION DIVISION.
       PROGRAM-ID. GOLDLOAN.
      * Synthetic. Gold loan: eligible amount by loan-to-value slab,
      * packed working fields, record-sequential input file.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT GOLD-FILE ASSIGN TO GOLDIN.
       DATA DIVISION.
       FILE SECTION.
       FD  GOLD-FILE.
       01  GOLD-REC.
           05 GR-LOAN       PIC X(6).
           05 GR-WEIGHT     PIC 9(4)V999.
           05 GR-PURITY     PIC 99.
              88 VALID-PURITY VALUES 18 20 22 24.
           05 GR-RATE       PIC 9(5)V99.
           05 GR-ASKED      PIC 9(7)V99.
       WORKING-STORAGE SECTION.
       77  WS-END           PIC 9 VALUE 0.
       01  WS-WORK.
           05 WS-PURE       PIC S9(4)V999 COMP-3.
           05 WS-VALUE      PIC S9(7)V99 COMP-3.
           05 WS-LTV        PIC 9V99.
           05 WS-ELIGIBLE   PIC S9(7)V99 COMP-3.
           05 WS-GRANTED    PIC S9(7)V99 COMP-3.
       01  WS-STATUS        PIC X(8).
       01  WS-VAL-OUT       PIC Z,ZZZ,ZZ9.99.
       01  WS-GRANT-OUT     PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT GOLD-FILE.
           PERFORM READ-PARA.
           PERFORM LOAN-PARA THRU LOAN-EXIT UNTIL WS-END = 1.
           CLOSE GOLD-FILE.
           STOP RUN.
       READ-PARA.
           READ GOLD-FILE AT END MOVE 1 TO WS-END.
       LOAN-PARA.
           MOVE 0 TO WS-VALUE WS-ELIGIBLE WS-GRANTED WS-LTV.
           IF NOT VALID-PURITY
               MOVE "PURITY" TO WS-STATUS
               GO TO LOAN-PRINT.
           COMPUTE WS-PURE = GR-WEIGHT * GR-PURITY / 24.
           COMPUTE WS-VALUE ROUNDED = WS-PURE * GR-RATE
               ON SIZE ERROR
                   MOVE "TOOBIG" TO WS-STATUS
                   GO TO LOAN-PRINT.
           EVALUATE TRUE
               WHEN WS-VALUE <= 250000   MOVE 0.85 TO WS-LTV
               WHEN WS-VALUE <= 500000   MOVE 0.80 TO WS-LTV
               WHEN OTHER                MOVE 0.75 TO WS-LTV
           END-EVALUATE.
           MULTIPLY WS-VALUE BY WS-LTV GIVING WS-ELIGIBLE.
           IF GR-ASKED > WS-ELIGIBLE
               MOVE WS-ELIGIBLE TO WS-GRANTED
               MOVE "REDUCED" TO WS-STATUS
           ELSE
               MOVE GR-ASKED TO WS-GRANTED
               MOVE "FULL" TO WS-STATUS.
       LOAN-PRINT.
           MOVE WS-VALUE TO WS-VAL-OUT.
           MOVE WS-GRANTED TO WS-GRANT-OUT.
           DISPLAY "LOAN=" GR-LOAN ";VALUE=" WS-VAL-OUT
               ";LTV=" WS-LTV ";GRANTED=" WS-GRANT-OUT
               ";STATUS=" WS-STATUS.
           PERFORM READ-PARA.
       LOAN-EXIT.
           EXIT.
