package com.solo.stocktablet;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class YahooFinanceService {

    private static final String SP500_CSV_URL = "https://yfiua.github.io/index-constituents/constituents-sp500.csv";
    private static final String NASDAQ100_CSV_URL = "https://yfiua.github.io/index-constituents/constituents-nasdaq100.csv";
    private static final String KOSPI100_PAGE_URL = "https://finance.naver.com/sise/entryJongmok.naver?type=KPI100&page=";

    private static final Pattern NAVER_STOCK_ROW = Pattern.compile(
            "<a\\s+href=\"/item/main\\.naver\\?code=(\\d{6})\"[^>]*class=\"company\"[^>]*>([^<]+)</a>",
            Pattern.CASE_INSENSITIVE
    );

    private static final Map<Models.MarketType, List<String>> SYMBOL_CACHE = new EnumMap<>(Models.MarketType.class);
    public static final Map<String, String> STOCK_NAMES = new HashMap<>();

    public static synchronized int getCachedSymbolCount(Models.MarketType market) {
        List<String> symbols = SYMBOL_CACHE.get(market);
        return symbols == null ? 0 : symbols.size();
    }

    public static synchronized void refreshSymbolUniverse(Models.MarketType market) throws Exception {
        if (market == Models.MarketType.US) {
            refreshUsSymbols();
        } else {
            refreshKospi100Symbols();
        }
    }

    public static synchronized void ensureSymbolUniverseLoaded(Models.MarketType market) throws Exception {
        List<String> symbols = SYMBOL_CACHE.get(market);
        if (symbols == null || symbols.isEmpty()) {
            refreshSymbolUniverse(market);
        }
    }

    public static List<Models.StockAnalysis> fetchMarket(Models.MarketType market, boolean refreshSymbols) throws Exception {
        if (refreshSymbols) {
            refreshSymbolUniverse(market);
        } else {
            ensureSymbolUniverseLoaded(market);
        }

        List<String> symbols;
        synchronized (YahooFinanceService.class) {
            symbols = new ArrayList<>(SYMBOL_CACHE.getOrDefault(market, new ArrayList<>()));
        }

        if (symbols.isEmpty()) {
            throw new IllegalStateException("종목 리스트를 불러오지 못했습니다.");
        }

        List<Models.StockAnalysis> out = new ArrayList<>();
        int workerCount = market == Models.MarketType.US ? 10 : 6;
        ExecutorService pool = Executors.newFixedThreadPool(workerCount);
        List<Future<Models.StockAnalysis>> futures = new ArrayList<>();

        try {
            for (String symbol : symbols) {
                futures.add(pool.submit(() -> {
                    try {
                        return fetchOne(symbol, market);
                    } catch (Exception ignored) {
                        return null;
                    }
                }));
            }

            for (Future<Models.StockAnalysis> future : futures) {
                try {
                    Models.StockAnalysis one = future.get();
                    if (one != null) out.add(one);
                } catch (Exception ignored) {
                    // 개인용 앱: 일부 종목 실패는 무시하고 계속 진행
                }
            }
        } finally {
            pool.shutdownNow();
        }

        out.sort(new Comparator<Models.StockAnalysis>() {
            @Override
            public int compare(Models.StockAnalysis o1, Models.StockAnalysis o2) {
                double s1 = o1.indicators.totalScore == null ? 0 : o1.indicators.totalScore;
                double s2 = o2.indicators.totalScore == null ? 0 : o2.indicators.totalScore;
                return Double.compare(s2, s1);
            }
        });
        return out;
    }

    private static void refreshUsSymbols() throws Exception {
        LinkedHashMap<String, String> merged = new LinkedHashMap<>();
        parseUsConstituentCsv(httpGet(SP500_CSV_URL), merged);
        parseUsConstituentCsv(httpGet(NASDAQ100_CSV_URL), merged);

        if (merged.isEmpty()) {
            throw new IllegalStateException("S&P500/Nasdaq100 리스트를 가져오지 못했습니다.");
        }

        SYMBOL_CACHE.put(Models.MarketType.US, new ArrayList<>(merged.keySet()));
        STOCK_NAMES.putAll(merged);
    }

    private static void refreshKospi100Symbols() throws Exception {
        LinkedHashMap<String, String> symbols = new LinkedHashMap<>();

        for (int page = 1; page <= 10; page++) {
            String html = httpGet(KOSPI100_PAGE_URL + page);
            Matcher matcher = NAVER_STOCK_ROW.matcher(html);
            while (matcher.find()) {
                String code = matcher.group(1);
                String name = htmlUnescape(matcher.group(2).trim());
                if (!symbols.containsKey(code)) {
                    symbols.put(code, name.isEmpty() ? code : name);
                }
            }
        }

        if (symbols.size() < 80) {
            throw new IllegalStateException("KOSPI100 리스트를 가져오지 못했습니다.");
        }

        SYMBOL_CACHE.put(Models.MarketType.KR, new ArrayList<>(symbols.keySet()));
        STOCK_NAMES.putAll(symbols);
    }

    private static void parseUsConstituentCsv(String csvText, LinkedHashMap<String, String> out) {
        String[] lines = csvText.split("\\r?\\n");
        for (int i = 1; i < lines.length; i++) {
            String line = lines[i].trim();
            if (line.isEmpty()) continue;

            List<String> cols = parseCsvLine(line);
            if (cols.isEmpty()) continue;

            String symbol = normalizeUsSymbol(cols.get(0));
            if (!isValidUsSymbol(symbol)) continue;

            String name = cols.size() > 1 ? cols.get(1).trim() : symbol;
            if (name.isEmpty()) name = symbol;

            if (!out.containsKey(symbol)) {
                out.put(symbol, htmlUnescape(name));
            }
        }
    }

    private static String normalizeUsSymbol(String rawSymbol) {
        if (rawSymbol == null) return "";
        String s = rawSymbol.trim().toUpperCase();
        s = s.replace('.', '-'); // BRK.B -> BRK-B (Yahoo ticker format)
        return s;
    }

    private static boolean isValidUsSymbol(String symbol) {
        if (symbol.isEmpty() || symbol.length() > 10) return false;
        return symbol.matches("[A-Z][A-Z0-9-]*");
    }

    private static List<String> parseCsvLine(String line) {
        List<String> out = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        boolean inQuotes = false;

        for (int i = 0; i < line.length(); i++) {
            char ch = line.charAt(i);
            if (ch == '"') {
                if (inQuotes && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    current.append('"');
                    i++;
                } else {
                    inQuotes = !inQuotes;
                }
            } else if (ch == ',' && !inQuotes) {
                out.add(current.toString());
                current.setLength(0);
            } else {
                current.append(ch);
            }
        }
        out.add(current.toString());

        return out;
    }

    private static Models.StockAnalysis fetchOne(String symbol, Models.MarketType market) throws Exception {
        String ticker = market == Models.MarketType.KR ? symbol + ".KS" : symbol;
        String url = "https://query1.finance.yahoo.com/v8/finance/chart/" + ticker + "?range=6mo&interval=1d";
        String body = httpGet(url);
        List<Models.PriceBar> bars = parseBars(body);
        if (bars.size() < 30) return null;

        double current = bars.get(bars.size() - 1).close;
        double prev = bars.get(bars.size() - 2).close;
        double change = current - prev;
        double pct = prev == 0 ? 0 : (change / prev) * 100;

        Models.IndicatorResult indicators = TechnicalAnalyzer.analyze(symbol, bars);
        return new Models.StockAnalysis(symbol, STOCK_NAMES.getOrDefault(symbol, symbol), market, current, change, pct, indicators);
    }

    private static List<Models.PriceBar> parseBars(String jsonText) {
        List<Models.PriceBar> bars = new ArrayList<>();
        try {
            JSONObject root = new JSONObject(jsonText);
            JSONObject result = root.getJSONObject("chart").getJSONArray("result").getJSONObject(0);

            var timestamps = result.getJSONArray("timestamp");
            var quote = result.getJSONObject("indicators").getJSONArray("quote").getJSONObject(0);

            var opens = quote.optJSONArray("open");
            var highs = quote.optJSONArray("high");
            var lows = quote.optJSONArray("low");
            var closes = quote.optJSONArray("close");
            var volumes = quote.optJSONArray("volume");

            for (int i = 0; i < timestamps.length(); i++) {
                if (opens == null || highs == null || lows == null || closes == null || volumes == null) continue;
                double open = opens.optDouble(i, Double.NaN);
                double high = highs.optDouble(i, Double.NaN);
                double low = lows.optDouble(i, Double.NaN);
                double close = closes.optDouble(i, Double.NaN);
                double volume = volumes.optDouble(i, Double.NaN);
                if (Double.isNaN(open) || Double.isNaN(high) || Double.isNaN(low) || Double.isNaN(close) || Double.isNaN(volume)) continue;
                bars.add(new Models.PriceBar(timestamps.getLong(i), open, high, low, close, volume));
            }
        } catch (Exception ignored) {
            // 개인 사용 앱: 파싱 실패 시 빈 리스트 반환
        }
        return bars;
    }

    private static String httpGet(String urlText) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(urlText).openConnection();
        conn.setRequestMethod("GET");
        conn.setConnectTimeout(12000);
        conn.setReadTimeout(12000);
        conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Android)");
        conn.setRequestProperty("Accept", "text/html,application/json,text/plain,*/*");

        int status = conn.getResponseCode();
        InputStream input = status >= 200 && status < 300 ? conn.getInputStream() : conn.getErrorStream();
        if (input == null) {
            throw new IllegalStateException("HTTP " + status + " (empty response): " + urlText);
        }

        Charset charset = StandardCharsets.UTF_8;
        String contentType = conn.getContentType();
        if (contentType != null) {
            String lower = contentType.toLowerCase();
            if (lower.contains("euc-kr")) {
                charset = Charset.forName("EUC-KR");
            }
        }

        StringBuilder sb = new StringBuilder();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(input, charset))) {
            String line;
            while ((line = br.readLine()) != null) sb.append(line).append('\n');
        }

        String body = sb.toString();
        if (status < 200 || status >= 300) {
            throw new IllegalStateException("HTTP " + status + ": " + urlText);
        }
        return body;
    }

    private static String htmlUnescape(String s) {
        return s
                .replace("&amp;", "&")
                .replace("&quot;", "\"")
                .replace("&#39;", "'")
                .replace("&lt;", "<")
                .replace("&gt;", ">")
                .trim();
    }
}
