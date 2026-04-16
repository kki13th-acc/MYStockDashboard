package com.solo.stocktablet;

public class Models {
    public enum MarketType { US, KR }

    public enum InvestmentOpinion {
        STRONG_BUY("강력매수"), BUY("매수"), HOLD("중립"), SELL("매도"), STRONG_SELL("강력매도");
        public final String label;
        InvestmentOpinion(String label) { this.label = label; }
    }

    public static class PriceBar {
        public final long timestamp;
        public final double open, high, low, close, volume;
        public PriceBar(long timestamp, double open, double high, double low, double close, double volume) {
            this.timestamp = timestamp;
            this.open = open;
            this.high = high;
            this.low = low;
            this.close = close;
            this.volume = volume;
        }
    }

    public static class IndicatorResult {
        public final String symbol;
        public final Double rsi14;
        public final String rsiSignal;
        public final Double macd, macdSignal, macdHistogram;
        public final String macdTrend;
        public final Double bbUpper, bbMiddle, bbLower;
        public final String bbPosition;
        public final Double ma5, ma20, ma60;
        public final String maTrend;
        public final Double volumeRatio;
        public final Double totalScore;
        public final InvestmentOpinion opinion;

        public IndicatorResult(String symbol, Double rsi14, String rsiSignal, Double macd, Double macdSignal, Double macdHistogram,
                               String macdTrend, Double bbUpper, Double bbMiddle, Double bbLower, String bbPosition,
                               Double ma5, Double ma20, Double ma60, String maTrend, Double volumeRatio, Double totalScore,
                               InvestmentOpinion opinion) {
            this.symbol = symbol;
            this.rsi14 = rsi14;
            this.rsiSignal = rsiSignal;
            this.macd = macd;
            this.macdSignal = macdSignal;
            this.macdHistogram = macdHistogram;
            this.macdTrend = macdTrend;
            this.bbUpper = bbUpper;
            this.bbMiddle = bbMiddle;
            this.bbLower = bbLower;
            this.bbPosition = bbPosition;
            this.ma5 = ma5;
            this.ma20 = ma20;
            this.ma60 = ma60;
            this.maTrend = maTrend;
            this.volumeRatio = volumeRatio;
            this.totalScore = totalScore;
            this.opinion = opinion;
        }
    }

    public static class StockAnalysis {
        public final String symbol;
        public final String name;
        public final MarketType market;
        public final double currentPrice;
        public final double change;
        public final double changePercent;
        public final IndicatorResult indicators;

        public StockAnalysis(String symbol, String name, MarketType market, double currentPrice, double change, double changePercent, IndicatorResult indicators) {
            this.symbol = symbol;
            this.name = name;
            this.market = market;
            this.currentPrice = currentPrice;
            this.change = change;
            this.changePercent = changePercent;
            this.indicators = indicators;
        }
    }
}
