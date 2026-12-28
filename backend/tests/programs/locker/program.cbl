>>SOURCE FORMAT IS FREE
*> Synthetic. Locker rent: rent by size, overdue months compound monthly.
*> Free-format source with inline comments and lower-case keywords.
identification division.
program-id. locker-rent.
environment division.
input-output section.
file-control.
    select locker-file assign to dynamic ws-file-name
        organization is line sequential.
data division.
file section.
fd locker-file.
01 locker-rec.
    05 lk-id            pic x(5).
    05 lk-size          pic x.
    05 lk-area          pic x.
    05 lk-late          pic 9(2).
    05 lk-visits        pic 9(3).
working-storage section.
01 ws-file-name         pic x(12) value "LOCKERS".
01 ws-eof               pic x value "n".
01 ws-rent              pic 9(5)v99.
01 ws-due               pic 9(6)v99.
01 ws-n                 pic 99.
01 ws-extra             pic 9(3).
01 ws-visit-fee         pic 9(5)v99.
01 ws-groups            pic 99.
01 ws-left              pic 99.
01 ws-total             pic 9(6)v99.
01 ws-total-out         pic $$$,$$9.99.
procedure division.
main-line.
    open input locker-file
    perform until ws-eof = "y"
        read locker-file
            at end move "y" to ws-eof
            not at end perform work-out-rent
        end-read
    end-perform
    close locker-file
    stop run.
work-out-rent.
    evaluate lk-size also lk-area
        when "S" also "R" move 1000 to ws-rent
        when "S" also any move 1500 to ws-rent
        when "M" also "R" move 2200 to ws-rent
        when "M" also any move 3000 to ws-rent
        when "L" also any move 6500.50 to ws-rent
        when other        move 9999.99 to ws-rent
    end-evaluate
    move ws-rent to ws-due
    *> 1.5% a month on the growing balance, rounded every month
    perform varying ws-n from 1 by 1 until ws-n > lk-late
        compute ws-due rounded = ws-due * 1.015
    end-perform
    move 0 to ws-visit-fee ws-extra
    if lk-visits > 12
        subtract 12 from lk-visits giving ws-extra
        *> 100 for every started group of 4 extra visits
        divide ws-extra by 4 giving ws-groups remainder ws-left
        if ws-left > 0 add 1 to ws-groups end-if
        multiply 100 by ws-groups giving ws-visit-fee
    end-if
    compute ws-total = ws-due + ws-visit-fee
    move ws-total to ws-total-out
    display "LOCKER=" lk-id ";DUE=" ws-due ";VISITFEE=" ws-visit-fee
        ";TOTAL=" ws-total-out.
