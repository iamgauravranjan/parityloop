import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class CobolDecimal {
    public static final int PRECISION = 60;
    public static final MathContext INTERMEDIATE_CONTEXT =
        new MathContext(PRECISION, RoundingMode.HALF_EVEN);

    private CobolDecimal() {}

    public static final class SizeError extends ArithmeticException {
        public SizeError(String message) { super(message); }
    }

    public static final class TypeError extends RuntimeException {
        public TypeError(String message) { super(message); }
    }

    public static BigDecimal D(BigDecimal value) {
        return value;
    }

    public static BigDecimal D(long value) {
        return BigDecimal.valueOf(value);
    }

    public static BigDecimal D(String value) {
        return new BigDecimal(value);
    }

    public static BigDecimal D(double value) {
        throw new TypeError("CobolDecimal refuses doubles; pass a String, int or BigDecimal");
    }

    private static BigDecimal quantum(int places) {
        return BigDecimal.ONE.movePointLeft(places);
    }

    public static BigDecimal parseDisplay(String text, int digits, int scale, boolean signed) {
        String raw = text.replace(" ", "0");
        boolean negative = false;
        if (signed && !raw.isEmpty()) {
            char first = raw.charAt(0);
            if (first == '+' || first == '-') {
                negative = first == '-';
                raw = raw.substring(1);
            } else {
                char last = raw.charAt(raw.length() - 1);
                if (last == '+' || last == '-') {
                    negative = last == '-';
                    raw = raw.substring(0, raw.length() - 1);
                } else {
                    String neg = "pqrstuvwxy";
                    int negIndex = neg.indexOf(last);
                    if (negIndex >= 0) {
                        negative = true;
                        raw = raw.substring(0, raw.length() - 1) + negIndex;
                    } else if (last == '}') {
                        negative = true;
                        raw = raw.substring(0, raw.length() - 1) + "0";
                    } else if ("JKLMNOPQR".indexOf(last) >= 0) {
                        negative = true;
                        raw = raw.substring(0, raw.length() - 1) +
                            ("JKLMNOPQR".indexOf(last) + 1);
                    } else {
                        String pos = "{ABCDEFGHI";
                        int posIndex = pos.indexOf(last);
                        if (posIndex >= 0) {
                            raw = raw.substring(0, raw.length() - 1) +
                                (posIndex == 0 ? "0" : posIndex);
                        }
                    }
                }
            }
        }
        if (raw.length() != digits || !raw.matches("\\d+")) {
            throw new IllegalArgumentException("not a " + digits + "-digit DISPLAY number: '" + text + "'");
        }
        BigDecimal value = new BigDecimal(raw).movePointLeft(scale);
        return negative ? value.negate() : value;
    }

    public static BigDecimal parseDisplay(String text, int digits, int scale) {
        return parseDisplay(text, digits, scale, false);
    }

    private static BigDecimal dropHighDigits(BigDecimal value, int intDigits) {
        BigDecimal limit = BigDecimal.TEN.pow(intDigits);
        BigDecimal magnitude = value.abs().remainder(limit);
        return value.signum() < 0 ? magnitude.negate() : magnitude;
    }

    public static BigDecimal compute(BigDecimal value, int places, boolean rounded,
                                     Integer intDigits, boolean onSizeError) {
        RoundingMode mode = rounded ? RoundingMode.HALF_UP : RoundingMode.DOWN;
        BigDecimal result = value.setScale(places, mode);
        if (intDigits != null && result.abs().compareTo(BigDecimal.TEN.pow(intDigits)) >= 0) {
            if (onSizeError) {
                throw new SizeError(result + " does not fit in " + intDigits + " integer digits");
            }
            result = dropHighDigits(result, intDigits);
        }
        return result;
    }

    public static BigDecimal compute(BigDecimal value, int places) {
        return compute(value, places, false, null, false);
    }

    public static BigDecimal compute(BigDecimal value, int places, boolean rounded) {
        return compute(value, places, rounded, null, false);
    }

    public static BigDecimal move(BigDecimal value, int intDigits, int places, boolean signed) {
        BigDecimal result = value.setScale(places, RoundingMode.DOWN);
        result = dropHighDigits(result, intDigits);
        if (!signed) result = result.abs();
        if (result.signum() == 0) return BigDecimal.ZERO.setScale(places);
        return result.signum() > 0 ? result : result;
    }

    public static String expandPic(String pic) {
        String p = pic.toUpperCase().replace(" ", "");
        Matcher matcher = Pattern.compile("(.)\\((\\d+)\\)").matcher(p);
        StringBuffer out = new StringBuffer();
        while (matcher.find()) {
            matcher.appendReplacement(out,
                Matcher.quoteReplacement(repeat(matcher.group(1), Integer.parseInt(matcher.group(2)))));
        }
        matcher.appendTail(out);
        return out.toString();
    }

    private static String repeat(String text, int count) {
        return text.repeat(count);
    }

    private static String zfill(String text, int width) {
        if (text.length() >= width) return text;
        return "0".repeat(width - text.length()) + text;
    }

    public static String formatDisplay(BigDecimal value, int intDigits, int places, boolean signed) {
        BigDecimal stored = move(value, intDigits, places, signed);
        String digits = zfill(stored.abs().movePointRight(places).toBigInteger().toString(),
            intDigits + places);
        if (places > 0) {
            digits = digits.substring(0, intDigits) + "." + digits.substring(intDigits);
        }
        if (!signed) return digits;
        return (stored.signum() < 0 ? "-" : "+") + digits;
    }

    private static final class Slot {
        final int index;
        final char kind;
        Slot(int index, char kind) { this.index = index; this.kind = kind; }
    }

    public static String formatEdited(BigDecimal value, String pic) {
        String p = expandPic(pic);
        String trailing = "";
        for (String tail : new String[]{"CR", "DB", "-", "+"}) {
            if (p.endsWith(tail) && p.length() > tail.length()) {
                trailing = tail;
                p = p.substring(0, p.length() - tail.length());
                break;
            }
        }
        String leadingSign = "";
        String floatChar = "";
        if (!p.isEmpty() && "+-$".indexOf(p.charAt(0)) >= 0 &&
            !(p.length() >= 2 && p.charAt(0) == p.charAt(1))) {
            leadingSign = p.substring(0, 1);
            p = p.substring(1);
        } else if (!p.isEmpty() && "+-$".indexOf(p.charAt(0)) >= 0 &&
                   p.length() >= 2 && p.charAt(0) == p.charAt(1)) {
            floatChar = p.substring(0, 1);
        }

        List<Slot> slots = new ArrayList<>();
        boolean seenFloat = false;
        int point = p.indexOf('.');
        for (int i = 0; i < p.length(); i++) {
            char ch = p.charAt(i);
            if ("9Z*".indexOf(ch) >= 0) slots.add(new Slot(i, ch));
            else if (!floatChar.isEmpty() && ch == floatChar.charAt(0)) {
                if (seenFloat) slots.add(new Slot(i, 'F'));
                seenFloat = true;
            }
        }
        int places = 0;
        for (Slot slot : slots) if (point != -1 && slot.index > point) places++;
        int intDigits = slots.size() - places;

        BigDecimal number = move(value, intDigits, places, true);
        boolean negative = number.signum() < 0;
        boolean sourceNegative = value.signum() < 0;
        String digits = zfill(number.abs().movePointRight(places).toBigInteger().toString(), slots.size());
        Map<Integer, Character> digitAt = new HashMap<>();
        Map<Integer, Character> kindAt = new HashMap<>();
        for (int n = 0; n < slots.size(); n++) {
            digitAt.put(slots.get(n).index, digits.charAt(n));
            kindAt.put(slots.get(n).index, slots.get(n).kind);
        }
        boolean allZero = digits.chars().allMatch(ch -> ch == '0');
        boolean everySuppressible = slots.stream().allMatch(s ->
            "Z*F".indexOf(s.kind) >= 0);
        boolean blankAll = allZero && everySuppressible && p.indexOf('*') < 0;

        StringBuilder out = new StringBuilder();
        boolean suppressing = true;
        Integer floatSignIndex = null;
        char fillFor = p.indexOf('*') >= 0 ? '*' : ' ';
        for (int i = 0; i < p.length(); i++) {
            char ch = p.charAt(i);
            if (kindAt.containsKey(i)) {
                char d = digitAt.get(i);
                char kind = kindAt.get(i);
                if (suppressing && "Z*F".indexOf(kind) >= 0 && d == '0' &&
                    !(point != -1 && i > point && !allZero)) {
                    out.append(kind == '*' ? '*' : ' ');
                    if (kind == 'F') floatSignIndex = out.length() - 1;
                } else {
                    suppressing = false;
                    out.append(d);
                }
            } else if (!floatChar.isEmpty() && ch == floatChar.charAt(0)) {
                out.append(' ');
                floatSignIndex = out.length() - 1;
            } else if (" ,B0/".indexOf(ch) >= 0 || ch == ',') {
                if (ch == ',') {
                    if (suppressing) out.append(fillFor);
                    else out.append(',');
                } else if (ch == 'B') {
                    if (suppressing) out.append(fillFor);
                    else out.append(' ');
                } else if (suppressing) out.append(fillFor);
                else out.append(ch == ' ' ? ' ' : ch);
            } else if (ch == '.') {
                suppressing = false;
                out.append('.');
            } else if (ch == 'V') {
            } else {
                out.append(ch);
            }
        }
        if (!floatChar.isEmpty()) {
            String symbol;
            if (floatChar.equals("$")) symbol = "$";
            else if (floatChar.equals("-")) symbol = negative ? "-" : " ";
            else symbol = negative ? "-" : "+";
            int target = floatSignIndex != null ? floatSignIndex : 0;
            out.setCharAt(target, symbol.charAt(0));
        }
        String text = out.toString();
        if (blankAll) text = " ".repeat(text.length());
        if (leadingSign.equals("-")) text = (negative ? "-" : " ") + text;
        else if (leadingSign.equals("+")) text = (negative ? "-" : "+") + text;
        else if (leadingSign.equals("$")) text = "$" + text;
        if (trailing.equals("-")) text += sourceNegative ? "-" : " ";
        else if (trailing.equals("+")) text += sourceNegative ? "-" : "+";
        else if (trailing.equals("CR") || trailing.equals("DB")) text += negative ? trailing : "  ";
        return text;
    }
}
