package com.solo.stocktablet;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class TechnicalAnalyzer {

    private static final Map<String, Double> WEIGHTS = new HashMap<>();
    static {
        WEIGHTS.put("rsi", 0.20);
        WEIGHTS.put("macd", 0.25);
        WEIGHTS.put("bollinger", 0.20);
        WEIGHTS.put("ma", 0.20);
        WEIGHTS.put("volume", 0.15);
    }

    public static Models.IndicatorResult analyze(String symbol, List<Models.PriceBar> bars) {
        if (bars.size() < 30) return empty(symbol);

        List<Double> closes = new ArrayList<>();
        List<Double> volumes = new ArrayList<>();
        for (Models.PriceBar bar : bars) {
            closes.add(bar.close);
            volumes.add(bar.volume);
        }

        double currentPrice = closes.get(closes.size() - 1);

        List<Double> rsiSeries = calculateRsi(closes, 14);
        Double rsi = last(rsiSeries);

        MacdResult macdData = calculateMacd(closes);
        Double macd = last(macdData.macd);
        Double macdSignal = last(macdData.signal);
        Double macdHist = last(macdData.histogram);
        Double prevMacdHist = macdData.histogram.size() > 1 ? macdData.histogram.get(macdData.histogram.size() - 2) : null;

        BbResult bb = calculateBollinger(closes, 20, 2.0);
        Double bbUpper = last(bb.upper);
        Double bbMiddle = last(bb.middle);
        Double bbLower = last(bb.lower);
        Double bbPercentB = last(bb.percentB);

        Double ma5 = last(simpleMovingAverage(closes, 5));
        Double ma20 = last(simpleMovingAverage(closes, 20));
        Double ma60 = last(simpleMovingAverage(closes, 60));
        Double volumeRatio = last(volumeRatio(volumes, 20));

        Double rsiScore = scoreRsi(rsi);
        Double macdScore = scoreMacd(macdHist, prevMacdHist);
        Double bbScore = scoreBollinger(bbPercentB);
        Double maScore = scoreMa(currentPrice, ma5, ma20, ma60);
        Double volScore = scoreVolume(volumeRatio);

        Double totalScore = totalScore(rsiScore, macdScore, bbScore, maScore, volScore);
        Models.InvestmentOpinion opinion = totalScore == null ? null : opinion(totalScore);

        String rsiSignal = rsi == null ? null : (rsi >= 70 ? "과매수" : (rsi <= 30 ? "과매도" : "중립"));
        String macdTrend = macdHist == null ? null : (macdHist > 0 ? "상승" : "하락");
        String bbPosition = (bbUpper != null && currentPrice > bbUpper) ? "상단돌파" : ((bbLower != null && currentPrice < bbLower) ? "하단돌파" : "밴드내");
        String maTrend = (ma5 != null && ma20 != null && ma60 != null && ma5 > ma20 && ma20 > ma60) ? "정배열"
                : (ma5 != null && ma20 != null && ma60 != null && ma5 < ma20 && ma20 < ma60) ? "역배열" : "혼조";

        return new Models.IndicatorResult(symbol, rsi, rsiSignal, macd, macdSignal, macdHist, macdTrend,
                bbUpper, bbMiddle, bbLower, bbPosition, ma5, ma20, ma60, maTrend, volumeRatio, totalScore, opinion);
    }

    private static Models.IndicatorResult empty(String symbol) {
        return new Models.IndicatorResult(symbol, null, null, null, null, null, null, null, null, null,
                null, null, null, null, null, null, null, null);
    }

    private static Double last(List<Double> values) {
        return values.isEmpty() ? null : values.get(values.size() - 1);
    }

    private static List<Double> calculateRsi(List<Double> closes, int period) {
        if (closes.size() < period + 1) return new ArrayList<>();

        List<Double> gains = new ArrayList<>();
        List<Double> losses = new ArrayList<>();
        for (int i = 0; i < closes.size(); i++) { gains.add(0.0); losses.add(0.0); }

        for (int i = 1; i < closes.size(); i++) {
            double delta = closes.get(i) - closes.get(i - 1);
            gains.set(i, Math.max(delta, 0));
            losses.set(i, Math.max(-delta, 0));
        }

        List<Double> avgGain = wilderEma(gains, period);
        List<Double> avgLoss = wilderEma(losses, period);
        List<Double> out = new ArrayList<>();
        for (int i = 0; i < closes.size(); i++) {
            Double g = avgGain.get(i);
            Double l = avgLoss.get(i);
            if (g == null || l == null || l == 0.0) continue;
            out.add(100 - (100 / (1 + (g / l))));
        }
        return out;
    }

    private static List<Double> wilderEma(List<Double> values, int period) {
        List<Double> out = new ArrayList<>();
        for (int i = 0; i < values.size(); i++) out.add(null);
        if (values.size() <= period) return out;

        double sum = 0;
        for (int i = 1; i <= period; i++) sum += values.get(i);
        double prev = sum / period;
        out.set(period, prev);

        for (int i = period + 1; i < values.size(); i++) {
            prev = ((prev * (period - 1)) + values.get(i)) / period;
            out.set(i, prev);
        }
        return out;
    }

    private static class MacdResult {
        List<Double> macd, signal, histogram;
        MacdResult(List<Double> macd, List<Double> signal, List<Double> histogram) { this.macd = macd; this.signal = signal; this.histogram = histogram; }
    }

    private static MacdResult calculateMacd(List<Double> closes) {
        List<Double> ema12 = compact(exponentialMovingAverage(closes, 12));
        List<Double> ema26 = compact(exponentialMovingAverage(closes, 26));

        int n = Math.min(ema12.size(), ema26.size());
        List<Double> macd = new ArrayList<>();
        for (int i = 0; i < n; i++) macd.add(ema12.get(ema12.size() - n + i) - ema26.get(ema26.size() - n + i));

        List<Double> signal = compact(exponentialMovingAverage(macd, 9));
        int m = Math.min(macd.size(), signal.size());
        List<Double> hist = new ArrayList<>();
        for (int i = 0; i < m; i++) hist.add(macd.get(macd.size() - m + i) - signal.get(signal.size() - m + i));

        return new MacdResult(macd, signal, hist);
    }

    private static class BbResult {
        List<Double> upper, middle, lower, percentB;
        BbResult(List<Double> upper, List<Double> middle, List<Double> lower, List<Double> percentB) {
            this.upper = upper; this.middle = middle; this.lower = lower; this.percentB = percentB;
        }
    }

    private static BbResult calculateBollinger(List<Double> closes, int period, double std) {
        List<Double> middle = simpleMovingAverage(closes, period);
        List<Double> stdev = rollingStd(closes, period);
        List<Double> upper = new ArrayList<>();
        List<Double> lower = new ArrayList<>();
        List<Double> pct = new ArrayList<>();

        List<Double> alignedClose = closes.subList(closes.size() - middle.size(), closes.size());
        for (int i = 0; i < middle.size(); i++) {
            double u = middle.get(i) + stdev.get(i) * std;
            double l = middle.get(i) - stdev.get(i) * std;
            upper.add(u);
            lower.add(l);
            double denom = (u - l);
            pct.add(denom == 0 ? 50.0 : ((alignedClose.get(i) - l) / denom) * 100);
        }
        return new BbResult(upper, middle, lower, pct);
    }

    private static List<Double> simpleMovingAverage(List<Double> values, int period) {
        List<Double> out = new ArrayList<>();
        if (values.size() < period) return out;
        double sum = 0;
        for (int i = 0; i < period; i++) sum += values.get(i);
        out.add(sum / period);
        for (int i = period; i < values.size(); i++) {
            sum += values.get(i) - values.get(i - period);
            out.add(sum / period);
        }
        return out;
    }

    private static List<Double> rollingStd(List<Double> values, int period) {
        List<Double> out = new ArrayList<>();
        if (values.size() < period) return out;
        for (int i = period - 1; i < values.size(); i++) {
            List<Double> w = values.subList(i - period + 1, i + 1);
            double mean = 0;
            for (Double d : w) mean += d;
            mean /= period;
            double var = 0;
            for (Double d : w) var += (d - mean) * (d - mean);
            var /= period;
            out.add(Math.sqrt(var));
        }
        return out;
    }

    private static List<Double> exponentialMovingAverage(List<Double> values, int period) {
        List<Double> out = new ArrayList<>();
        for (int i = 0; i < values.size(); i++) out.add(null);
        if (values.size() < period) return out;

        double k = 2.0 / (period + 1.0);
        double prev = 0;
        for (int i = 0; i < period; i++) prev += values.get(i);
        prev /= period;
        out.set(period - 1, prev);

        for (int i = period; i < values.size(); i++) {
            prev = values.get(i) * k + prev * (1 - k);
            out.set(i, prev);
        }
        return out;
    }

    private static List<Double> compact(List<Double> values) {
        List<Double> out = new ArrayList<>();
        for (Double d : values) if (d != null && !d.isNaN()) out.add(d);
        return out;
    }

    private static List<Double> volumeRatio(List<Double> volumes, int period) {
        List<Double> ma = simpleMovingAverage(volumes, period);
        if (ma.isEmpty()) return new ArrayList<>();
        List<Double> aligned = volumes.subList(volumes.size() - ma.size(), volumes.size());
        List<Double> out = new ArrayList<>();
        for (int i = 0; i < ma.size(); i++) out.add(ma.get(i) == 0.0 ? 0.0 : aligned.get(i) / ma.get(i));
        return out;
    }

    private static Double scoreRsi(Double rsi) {
        if (rsi == null || rsi.isNaN()) return null;
        if (rsi <= 30) return 100.0;
        if (rsi >= 70) return 0.0;
        if (rsi <= 50) return 100 - (rsi - 30) * (50.0 / 20.0);
        return 50 - (rsi - 50) * (50.0 / 20.0);
    }

    private static Double scoreMacd(Double hist, Double prev) {
        if (hist == null || hist.isNaN()) return null;
        boolean increasing = prev != null && hist > prev;
        if (hist > 0 && increasing) return Math.min(100.0, 70 + Math.abs(hist) * 10);
        if (hist > 0) return Math.max(50.0, 70 - Math.abs(hist) * 5);
        if (hist < 0 && increasing) return Math.min(70.0, 30 + Math.abs(hist) * 10);
        if (hist < 0) return Math.max(0.0, 30 - Math.abs(hist) * 10);
        return 50.0;
    }

    private static Double scoreBollinger(Double percentB) {
        if (percentB == null || percentB.isNaN()) return null;
        if (percentB <= 0) return 100.0;
        if (percentB >= 100) return 0.0;
        return 100 - percentB;
    }

    private static Double scoreMa(double current, Double ma5, Double ma20, Double ma60) {
        if (ma5 == null && ma20 == null && ma60 == null) return null;
        double score = 50.0;
        if (ma5 != null) score += current > ma5 ? 15 : -15;
        if (ma20 != null) score += current > ma20 ? 10 : -10;
        if (ma60 != null) score += current > ma60 ? 10 : -10;
        if (ma5 != null && ma20 != null && ma60 != null) {
            if (ma5 > ma20 && ma20 > ma60) score += 15;
            else if (ma5 < ma20 && ma20 < ma60) score -= 15;
        }
        return Math.max(0, Math.min(100, score));
    }

    private static Double scoreVolume(Double ratio) {
        if (ratio == null || ratio.isNaN()) return null;
        if (ratio >= 2.0) return 100.0;
        if (ratio >= 1.0) return 50 + (ratio - 1.0) * 50;
        if (ratio >= 0.5) return 20 + (ratio - 0.5) * 60;
        return Math.max(0.0, ratio * 40);
    }

    private static Double totalScore(Double rsi, Double macd, Double bb, Double ma, Double volume) {
        Map<String, Double> scores = new HashMap<>();
        scores.put("rsi", rsi);
        scores.put("macd", macd);
        scores.put("bollinger", bb);
        scores.put("ma", ma);
        scores.put("volume", volume);

        double weighted = 0;
        double totalWeight = 0;
        for (Map.Entry<String, Double> e : scores.entrySet()) {
            if (e.getValue() != null) {
                double w = WEIGHTS.get(e.getKey());
                weighted += e.getValue() * w;
                totalWeight += w;
            }
        }
        if (totalWeight == 0) return null;
        return Math.round((weighted / totalWeight) * 10.0) / 10.0;
    }

    private static Models.InvestmentOpinion opinion(Double score) {
        if (score >= 80) return Models.InvestmentOpinion.STRONG_BUY;
        if (score >= 60) return Models.InvestmentOpinion.BUY;
        if (score >= 40) return Models.InvestmentOpinion.HOLD;
        if (score >= 20) return Models.InvestmentOpinion.SELL;
        return Models.InvestmentOpinion.STRONG_SELL;
    }
}
