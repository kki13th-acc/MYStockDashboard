package com.solo.stocktablet;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Button;
import android.widget.ListView;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.TextView;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {

    private TextView tvStatus, tvDetail, tvDetailTitle;
    private Button btnRefresh;
    private RadioGroup marketGroup;
    private RadioButton radioUs, radioKr;
    private ListView listStocks;

    private Models.MarketType currentMarket = Models.MarketType.US;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    private final List<Models.StockAnalysis> currentItems = new ArrayList<>();
    private DesktopStockAdapter stockAdapter;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        tvStatus = findViewById(R.id.tvStatus);
        tvDetail = findViewById(R.id.tvDetail);
        tvDetailTitle = findViewById(R.id.tvDetailTitle);
        btnRefresh = findViewById(R.id.btnRefresh);
        marketGroup = findViewById(R.id.marketGroup);
        radioUs = findViewById(R.id.radioUs);
        radioKr = findViewById(R.id.radioKr);
        listStocks = findViewById(R.id.listStocks);

        stockAdapter = new DesktopStockAdapter(this);
        listStocks.setAdapter(stockAdapter);

        radioUs.setChecked(true);
        applyMarketToggleStyle();

        marketGroup.setOnCheckedChangeListener((group, checkedId) -> {
            currentMarket = checkedId == radioKr.getId() ? Models.MarketType.KR : Models.MarketType.US;
            applyMarketToggleStyle();
            loadMarketData(false);
        });

        btnRefresh.setOnClickListener(v -> loadMarketData(true));

        listStocks.setOnItemClickListener((parent, view, position, id) -> {
            if (position >= 0 && position < currentItems.size()) {
                stockAdapter.setSelectedPosition(position);
                showDetail(currentItems.get(position));
            }
        });

        loadMarketData(true);
    }

    private void applyMarketToggleStyle() {
        styleToggleButton(radioUs, radioUs.isChecked());
        styleToggleButton(radioKr, radioKr.isChecked());
    }

    private void styleToggleButton(RadioButton button, boolean selected) {
        button.setBackgroundResource(selected ? R.drawable.bg_button_accent : R.drawable.bg_button_ghost);
        button.setTextColor(selected ? getColor(android.R.color.white) : getColor(R.color.text_primary));
    }

    private void loadMarketData(boolean refreshUniverse) {
        String modeText = refreshUniverse ? "종목리스트+시세 로딩중..." : "시세 로딩중...";
        tvStatus.setText(currentMarket.name() + " " + modeText);
        btnRefresh.setEnabled(false);

        executor.execute(() -> {
            try {
                List<Models.StockAnalysis> list = YahooFinanceService.fetchMarket(currentMarket, refreshUniverse);
                int listedCount = YahooFinanceService.getCachedSymbolCount(currentMarket);

                mainHandler.post(() -> {
                    currentItems.clear();
                    currentItems.addAll(list);
                    stockAdapter.submit(list);

                    if (!list.isEmpty()) {
                        stockAdapter.setSelectedPosition(0);
                        showDetail(list.get(0));
                    } else {
                        tvDetailTitle.setText("상세 분석");
                        tvDetail.setText("데이터를 가져오지 못했습니다. 네트워크 상태를 확인하세요.");
                    }

                    String now = new SimpleDateFormat("HH:mm:ss", Locale.KOREA).format(new Date());
                    tvStatus.setText(currentMarket.name() + " 리스트 " + listedCount + "종목 · 분석 " + list.size() + "종목 · 업데이트 " + now);
                    btnRefresh.setEnabled(true);
                });
            } catch (Exception e) {
                mainHandler.post(() -> {
                    tvStatus.setText("오류: " + e.getMessage());
                    tvDetailTitle.setText("상세 분석");
                    tvDetail.setText("데이터 수집 실패\n\n" + e);
                    btnRefresh.setEnabled(true);
                });
            }
        });
    }

    private void showDetail(Models.StockAnalysis item) {
        Models.IndicatorResult i = item.indicators;

        tvDetailTitle.setText(item.symbol + " · " + item.name);

        String text = "■ Market Snapshot\n" +
                "현재가   : " + format(item.currentPrice) + "\n" +
                "변동액   : " + format(item.change) + "\n" +
                "변동률   : " + String.format("%+.2f%%", item.changePercent) + "\n\n" +
                "■ Composite Score\n" +
                "종합점수 : " + (i.totalScore == null ? "-" : String.format("%.1f / 100", i.totalScore)) + "\n" +
                "투자의견 : " + (i.opinion == null ? "분석불가" : i.opinion.label) + "\n\n" +
                "■ Technical Indicators\n" +
                "RSI(14)        : " + format(i.rsi14) + "  [" + safe(i.rsiSignal) + "]\n" +
                "MACD           : " + format(i.macd) + "\n" +
                "MACD Signal    : " + format(i.macdSignal) + "\n" +
                "MACD Histogram : " + format(i.macdHistogram) + "  [" + safe(i.macdTrend) + "]\n\n" +
                "Bollinger Upper: " + format(i.bbUpper) + "\n" +
                "Bollinger Mid  : " + format(i.bbMiddle) + "\n" +
                "Bollinger Lower: " + format(i.bbLower) + "\n" +
                "BB Position    : " + safe(i.bbPosition) + "\n\n" +
                "MA 5 / 20 / 60 : " + format(i.ma5) + " / " + format(i.ma20) + " / " + format(i.ma60) + "\n" +
                "MA Trend       : " + safe(i.maTrend) + "\n" +
                "Volume Ratio   : " + format(i.volumeRatio) + "\n\n" +
                "※ PC 버전 디자인 톤(다크 카드/테이블/배지)으로 재구성\n" +
                "※ 전략 규칙은 기존 Git 로직(RSI/MACD/BB/MA/거래량 가중치) 동일";

        tvDetail.setText(text);
    }

    private String format(Double v) {
        return v == null ? "-" : String.format("%.4f", v);
    }

    private String safe(String v) {
        return v == null ? "-" : v;
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        executor.shutdownNow();
    }
}
