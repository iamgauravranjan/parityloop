import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Reference port of CARDINT (adapted from AWS CardDemo CBACT04C, Apache-2.0), written by hand.
 * Used by tests and the offline fake. As in the COBOL, the last account in the file is never updated.
 */
public class Ported {
    private static BigDecimal store(BigDecimal value, int intDigits) {
        return CobolDecimal.compute(value, 2, false, intDigits, false);
    }

    public static void main(String[] args) throws IOException {
        String lastAccount = null;
        BigDecimal total = BigDecimal.ZERO;
        BigDecimal balance = BigDecimal.ZERO;
        for (String r : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            String account = r.substring(0, 11);
            BigDecimal amount = CobolDecimal.parseDisplay(r.substring(17, 28), 11, 2, true);
            String updated = "NONE       ";
            BigDecimal updatedBalance = BigDecimal.ZERO;
            if (!account.equals(lastAccount)) {
                if (lastAccount != null) {
                    balance = store(balance.add(total), 10);
                    updated = lastAccount;
                    updatedBalance = balance;
                }
                total = BigDecimal.ZERO;
                lastAccount = account;
                balance = CobolDecimal.parseDisplay(r.substring(28, 40), 12, 2, true);
            }
            String rateText = r.charAt(40) == 'Y' ? r.substring(41, 47) : r.substring(47, 53);
            BigDecimal rate = CobolDecimal.parseDisplay(rateText, 6, 2);
            BigDecimal interest = BigDecimal.ZERO;
            if (rate.signum() != 0) {
                interest = store(amount.multiply(rate)
                    .divide(BigDecimal.valueOf(1200), CobolDecimal.INTERMEDIATE_CONTEXT), 9);
                total = store(total.add(interest), 9);
            }
            System.out.println("ACCT=" + account
                + ";CATEGORY=" + r.substring(11, 13) + "-" + r.substring(13, 17)
                + ";INTEREST=" + CobolDecimal.formatEdited(interest, "-(9)9.99")
                + ";ACCT-INTEREST=" + CobolDecimal.formatEdited(total, "-(9)9.99")
                + ";UPDATED-ACCT=" + updated
                + ";UPDATED-BALANCE=" + CobolDecimal.formatEdited(updatedBalance, "-(10)9.99"));
        }
    }
}
