      ******************************************************************
      * Program     : CARDINT.CBL
      * Function    : Monthly interest on credit card balances.
      *
      * MODIFIED COPY of CBACT04C.CBL from AWS CardDemo:
      *   github.com/aws-samples/aws-mainframe-modernization-carddemo
      * Changes made for ParityLoop (2026):
      *   - The indexed files (category balance, account, disclosure
      *     group) are joined into one text record per balance; the
      *     card cross-reference file is left out.
      *   - The transaction file, the account rewrite, timestamps and
      *     file status checks are left out. One result line is
      *     displayed per record instead. It names the account whose
      *     balance was updated, if any, while this record was read.
      *   - The interest shown is set to 0 when the rate is 0.
      * The main loop, the default-rate rule and the interest formula
      * are as in the original.
      ******************************************************************
      * Copyright Amazon.com, Inc. or its affiliates.
      * All Rights Reserved.
      *
      * Licensed under the Apache License, Version 2.0 (the "License").
      * You may not use this file except in compliance with the License.
      * You may obtain a copy of the License at
      *
      *    http://www.apache.org/licenses/LICENSE-2.0
      *
      * Unless required by applicable law or agreed to in writing,
      * software distributed under the License is distributed on an
      * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND,
      * either express or implied. See the License for the specific
      * language governing permissions and limitations under the License
      ******************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID.    CARDINT.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TCATBAL-FILE ASSIGN TO "TCATBALF"
                  ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  TCATBAL-FILE.
       01  TRAN-CAT-BAL-RECORD.
           05  TRANCAT-ACCT-ID         PIC 9(11).
           05  TRANCAT-TYPE-CD         PIC X(02).
           05  TRANCAT-CD              PIC 9(04).
           05  TRAN-CAT-BAL            PIC S9(09)V99.
           05  ACCT-CURR-BAL           PIC S9(10)V99.
           05  DISCGRP-FOUND           PIC X(01).
           05  GROUP-INT-RATE          PIC 9(04)V99.
           05  DEFAULT-INT-RATE        PIC 9(04)V99.
       WORKING-STORAGE SECTION.
       01  END-OF-FILE                 PIC X(01)    VALUE 'N'.
       01  DIS-INT-RATE                PIC S9(04)V99.
       01  WS-MISC-VARS.
           05 WS-LAST-ACCT-NUM         PIC X(11) VALUE SPACES.
           05 WS-MONTHLY-INT           PIC S9(09)V99.
           05 WS-TOTAL-INT             PIC S9(09)V99.
           05 WS-FIRST-TIME            PIC X(01) VALUE 'Y'.
           05 WS-ACCT-BAL              PIC S9(10)V99.
       01  WS-OUTPUT.
           05 WS-UPD-ACCT              PIC X(11).
           05 WS-UPD-BAL               PIC S9(10)V99.
           05 WS-INT-OUT               PIC -(9)9.99.
           05 WS-TOT-OUT               PIC -(9)9.99.
           05 WS-BAL-OUT               PIC -(10)9.99.
       PROCEDURE DIVISION.
           OPEN INPUT TCATBAL-FILE.

           PERFORM UNTIL END-OF-FILE = 'Y'
               IF  END-OF-FILE = 'N'
                   PERFORM 1000-TCATBALF-GET-NEXT
                   IF  END-OF-FILE = 'N'
                     MOVE 'NONE' TO WS-UPD-ACCT
                     MOVE 0 TO WS-UPD-BAL
                     MOVE 0 TO WS-MONTHLY-INT
                     IF TRANCAT-ACCT-ID NOT= WS-LAST-ACCT-NUM
                       IF WS-FIRST-TIME NOT = 'Y'
                          PERFORM 1050-UPDATE-ACCOUNT
                       ELSE
                          MOVE 'N' TO WS-FIRST-TIME
                       END-IF
                       MOVE 0 TO WS-TOTAL-INT
                       MOVE TRANCAT-ACCT-ID TO WS-LAST-ACCT-NUM
                       MOVE ACCT-CURR-BAL TO WS-ACCT-BAL
                     END-IF
                     PERFORM 1200-GET-INTEREST-RATE
                     IF DIS-INT-RATE NOT = 0
                       PERFORM 1300-COMPUTE-INTEREST
                     END-IF
                     PERFORM 1500-DISPLAY-RESULT
                   END-IF
               ELSE
                    PERFORM 1050-UPDATE-ACCOUNT
               END-IF
           END-PERFORM.

           CLOSE TCATBAL-FILE.
           STOP RUN.
      *---------------------------------------------------------------*
       1000-TCATBALF-GET-NEXT.
           READ TCATBAL-FILE
               AT END MOVE 'Y' TO END-OF-FILE
           END-READ.
      *---------------------------------------------------------------*
       1050-UPDATE-ACCOUNT.
           ADD WS-TOTAL-INT  TO WS-ACCT-BAL
           MOVE WS-LAST-ACCT-NUM TO WS-UPD-ACCT
           MOVE WS-ACCT-BAL TO WS-UPD-BAL.
      *---------------------------------------------------------------*
       1200-GET-INTEREST-RATE.
           IF  DISCGRP-FOUND = 'Y'
               MOVE GROUP-INT-RATE TO DIS-INT-RATE
           ELSE
               MOVE DEFAULT-INT-RATE TO DIS-INT-RATE
           END-IF.
      *---------------------------------------------------------------*
       1300-COMPUTE-INTEREST.
           COMPUTE WS-MONTHLY-INT
            = ( TRAN-CAT-BAL * DIS-INT-RATE) / 1200

           ADD WS-MONTHLY-INT  TO WS-TOTAL-INT.
      *---------------------------------------------------------------*
       1500-DISPLAY-RESULT.
           MOVE WS-MONTHLY-INT TO WS-INT-OUT
           MOVE WS-TOTAL-INT TO WS-TOT-OUT
           MOVE WS-UPD-BAL TO WS-BAL-OUT
           DISPLAY "ACCT=" TRANCAT-ACCT-ID
               ";CATEGORY=" TRANCAT-TYPE-CD "-" TRANCAT-CD
               ";INTEREST=" WS-INT-OUT ";ACCT-INTEREST=" WS-TOT-OUT
               ";UPDATED-ACCT=" WS-UPD-ACCT
               ";UPDATED-BALANCE=" WS-BAL-OUT.
