"""The worksheet functions of Excel 2000 by category, with the names of their arguments: [x] may be left out, "..." = as many more as needed.
What a function and its arguments do is told by LibreOffice (com.sun.star.sheet.FunctionDescriptions), which also does the calculation."""

TABLE = {
    'Financial': """DB cost salvage life period [month]|DDB cost salvage life period [factor]|FV rate nper pmt [pv] [type]|IPMT rate per nper pv [fv] [type]|IRR values [guess]|MIRR values finance_rate reinvest_rate
NPER rate pmt pv [fv] [type]|NPV rate value1 [value2] ...|PMT rate nper pv [fv] [type]|PPMT rate per nper pv [fv] [type]|PV rate nper pmt [fv] [type]|RATE nper pmt pv [fv] [type] [guess]
SLN cost salvage life|SYD cost salvage life per|VDB cost salvage life start_period end_period [factor] [no_switch]""",
    'Date & Time': """DATE year month day|DATEVALUE date_text|DAY serial_number|DAYS360 start_date end_date [method]|HOUR serial_number|MINUTE serial_number|MONTH serial_number|NOW|SECOND serial_number
TIME hour minute second|TIMEVALUE time_text|TODAY|WEEKDAY serial_number [return_type]|YEAR serial_number""",
    'Math & Trig': """ABS number|ACOS number|ACOSH number|ASIN number|ASINH number|ATAN number|ATAN2 x_num y_num|ATANH number|CEILING number significance|COMBIN number number_chosen|COS number|COSH number|DEGREES angle
EVEN number|EXP number|FACT number|FLOOR number significance|INT number|LN number|LOG number [base]|LOG10 number|MDETERM array|MINVERSE array|MMULT array1 array2|MOD number divisor|ODD number|PI|POWER number power
PRODUCT number1 [number2] ...|RADIANS angle|RAND|ROMAN number [form]|ROUND number num_digits|ROUNDDOWN number num_digits|ROUNDUP number num_digits|SIGN number|SIN number|SINH number|SQRT number
SUBTOTAL function_num ref1 ...|SUM number1 [number2] ...|SUMIF range criteria [sum_range]|SUMPRODUCT array1 [array2] [array3] ...|SUMSQ number1 [number2] ...|SUMX2MY2 array_x array_y|SUMX2PY2 array_x array_y
SUMXMY2 array_x array_y|TAN number|TANH number|TRUNC number [num_digits]""",
    'Statistical': """AVEDEV number1 [number2] ...|AVERAGE number1 [number2] ...|AVERAGEA value1 [value2] ...|BETADIST x alpha beta [A] [B]|BETAINV probability alpha beta [A] [B]|BINOMDIST number_s trials probability_s cumulative
CHIDIST x deg_freedom|CHIINV probability deg_freedom|CHITEST actual_range expected_range|CONFIDENCE alpha standard_dev size|CORREL array1 array2|COUNT value1 [value2] ...|COUNTA value1 [value2] ...|COUNTBLANK range
COUNTIF range criteria|COVAR array1 array2|CRITBINOM trials probability_s alpha|DEVSQ number1 [number2] ...|EXPONDIST x lambda cumulative|FDIST x deg_freedom1 deg_freedom2|FINV probability deg_freedom1 deg_freedom2
FISHER x|FISHERINV y|FORECAST x known_y's known_x's|FREQUENCY data_array bins_array|FTEST array1 array2|GAMMADIST x alpha beta cumulative|GAMMAINV probability alpha beta|GAMMALN x|GEOMEAN number1 [number2] ...
GROWTH known_y's [known_x's] [new_x's] [const]|HARMEAN number1 [number2] ...|HYPGEOMDIST sample_s number_sample population_s number_population|INTERCEPT known_y's known_x's|KURT number1 [number2] ...|LARGE array k
LINEST known_y's [known_x's] [const] [stats]|LOGEST known_y's [known_x's] [const] [stats]|LOGINV probability mean standard_dev|LOGNORMDIST x mean standard_dev|MAX number1 [number2] ...|MAXA value1 [value2] ...
MEDIAN number1 [number2] ...|MIN number1 [number2] ...|MINA value1 [value2] ...|MODE number1 [number2] ...|NEGBINOMDIST number_f number_s probability_s|NORMDIST x mean standard_dev cumulative
NORMINV probability mean standard_dev|NORMSDIST z|NORMSINV probability|PEARSON array1 array2|PERCENTILE array k|PERCENTRANK array x [significance]|PERMUT number number_chosen|POISSON x mean cumulative
PROB x_range prob_range lower_limit [upper_limit]|QUARTILE array quart|RANK number ref [order]|RSQ known_y's known_x's|SKEW number1 [number2] ...|SLOPE known_y's known_x's|SMALL array k|STANDARDIZE x mean standard_dev
STDEV number1 [number2] ...|STDEVA value1 [value2] ...|STDEVP number1 [number2] ...|STDEVPA value1 [value2] ...|STEYX known_y's known_x's|TDIST x deg_freedom tails|TINV probability deg_freedom
TREND known_y's [known_x's] [new_x's] [const]|TRIMMEAN array percent|TTEST array1 array2 tails type|VAR number1 [number2] ...|VARA value1 [value2] ...|VARP number1 [number2] ...|VARPA value1 [value2] ...
WEIBULL x alpha beta cumulative|ZTEST array x [sigma]""",
    'Lookup & Reference': """ADDRESS row_num column_num [abs_num] [a1] [sheet_text]|AREAS reference|CHOOSE index_num value1 [value2] ...|COLUMN [reference]|COLUMNS array|GETPIVOTDATA pivot_table name|HLOOKUP lookup_value table_array row_index_num [range_lookup]
HYPERLINK link_location [friendly_name]|INDEX array row_num [column_num]|INDIRECT ref_text [a1]|LOOKUP lookup_value lookup_vector [result_vector]|MATCH lookup_value lookup_array [match_type]|OFFSET reference rows cols [height] [width]
ROW [reference]|ROWS array|TRANSPOSE array|VLOOKUP lookup_value table_array col_index_num [range_lookup]""",
    'Database': '|'.join(n + ' database field criteria' for n in 'DAVERAGE DCOUNT DCOUNTA DGET DMAX DMIN DPRODUCT DSTDEV DSTDEVP DSUM DVAR DVARP'.split()),
    'Text': """CHAR number|CLEAN text|CODE text|CONCATENATE text1 [text2] ...|DOLLAR number [decimals]|EXACT text1 text2|FIND find_text within_text [start_num]|FIXED number [decimals] [no_commas]|LEFT text [num_chars]|LEN text|LOWER text
MID text start_num num_chars|PROPER text|REPLACE old_text start_num num_chars new_text|REPT text number_times|RIGHT text [num_chars]|SEARCH find_text within_text [start_num]|SUBSTITUTE text old_text new_text [instance_num]
T value|TEXT value format_text|TRIM text|UPPER text|VALUE text""",
    'Logical': 'AND logical1 [logical2] ...|FALSE|IF logical_test [value_if_true] [value_if_false]|NOT logical|OR logical1 [logical2] ...|TRUE',
    'Information': """CELL info_type [reference]|ERROR.TYPE error_val|INFO type_text|ISBLANK value|ISERR value|ISERROR value|ISLOGICAL value|ISNA value|ISNONTEXT value|ISNUMBER value|ISREF value|ISTEXT value|N value|NA|TYPE value""",
}

GROUPS, ARGS, MORE = {}, {}, set()
for _group, _t in TABLE.items():
    GROUPS[_group] = []
    for _x in _t.replace('\n', '|').split('|'):
        _n, *_a = _x.split()
        GROUPS[_group].append(_n)
        if _a and _a[-1] == '...':
            MORE.add(_n)
            _a.pop()
        ARGS[_n] = [(x.strip('[]'), x[0] == '[') for x in _a]
FIRST = ['SUM', 'AVERAGE', 'IF', 'HYPERLINK', 'COUNT', 'MAX', 'SIN', 'SUMIF', 'PMT', 'STDEV']            # Most Recently Used, before anything was used


def syntax(name):
    a = [x for x, _ in ARGS[name]]
    if name in MORE:
        if a[-1][-1:].isdigit() and len(a) < 2:
            a.append(a[-1].rstrip('0123456789') + '2')
        a.append('...')
    return '%s(%s)' % (name, ','.join(a))


def argument(name, i):
    """(its name, may it be left out); beyond the table: number3, number4 ..."""
    a = ARGS[name]
    if i < len(a):
        return a[i]
    return (a[-1][0].rstrip('0123456789') + str(int(a[-1][0][len(a[-1][0].rstrip('0123456789')):] or 1) + i - len(a) + 1), True) if name in MORE else ('', True)


def kind(name):
    """what stands grey behind an empty field"""
    n = name.lower()
    for words, t in ((('range_lookup', 'logical', 'cumulative', 'const', 'stats', 'no_commas', 'no_switch', 'a1', 'method'), 'logical'), (('ref_text', 'text', 'friendly', 'link_location', 'info_type'), 'text'),
                     (('table_array', 'database', 'array', 'known_', 'new_x', 'vector', 'values'), 'number' if 'table' not in n else 'number'), (('range', 'reference', 'ref'), 'reference'),
                     (('value', 'criteria', 'field', 'error_val', 'name'), 'any')):
        if any(w == n if w in ('a1', 'const') else w in n for w in words):
            return 'array' if t == 'number' and 'table' not in n else t
    return 'number'
