package com.solo.stocktablet;

import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.ProgressBar;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

public class DesktopStockAdapter extends BaseAdapter {

    private final Context context;
    private final LayoutInflater inflater;
    private final List<Models.StockAnalysis> items = new ArrayList<>();
    private int selectedPosition = -1;

    public DesktopStockAdapter(Context context) {
        this.context = context;
        this.inflater = LayoutInflater.from(context);
    }

    public void submit(List<Models.StockAnalysis> newItems) {
        items.clear();
        items.addAll(newItems);
        if (selectedPosition >= items.size()) selectedPosition = -1;
        notifyDataSetChanged();
    }

    public void setSelectedPosition(int selectedPosition) {
        this.selectedPosition = selectedPosition;
        notifyDataSetChanged();
    }

    @Override
    public int getCount() {
        return items.size();
    }

    @Override
    public Models.StockAnalysis getItem(int position) {
        return items.get(position);
    }

    @Override
    public long getItemId(int position) {
        return position;
    }

    @Override
    public View getView(int position, View convertView, ViewGroup parent) {
        ViewHolder holder;
        if (convertView == null) {
            convertView = inflater.inflate(R.layout.item_stock, parent, false);
            holder = new ViewHolder(convertView);
            convertView.setTag(holder);
        } else {
            holder = (ViewHolder) convertView.getTag();
        }

        Models.StockAnalysis item = getItem(position);
        Models.IndicatorResult indicator = item.indicators;

        holder.tvSymbol.setText(item.symbol);
        holder.tvName.setText(item.name);

        holder.tvPrice.setText(String.format("%,.2f", item.currentPrice));

        String changeText = String.format("%+.2f%%", item.changePercent);
        holder.tvChange.setText(changeText);
        if (item.changePercent > 0) {
            holder.tvChange.setTextColor(context.getColor(R.color.strong_buy));
        } else if (item.changePercent < 0) {
            holder.tvChange.setTextColor(context.getColor(R.color.sell));
        } else {
            holder.tvChange.setTextColor(context.getColor(R.color.text_muted));
        }

        double score = indicator.totalScore == null ? 0.0 : indicator.totalScore;
        holder.tvScoreValue.setText(indicator.totalScore == null ? "-" : String.format("%.1f", indicator.totalScore));
        holder.progressScore.setProgress((int) Math.max(0, Math.min(100, Math.round(score))));

        String opinion = indicator.opinion == null ? "분석불가" : indicator.opinion.label;
        holder.tvOpinion.setText(opinion);
        styleOpinionBadge(holder.tvOpinion, indicator.opinion);

        if (position == selectedPosition) {
            convertView.setBackgroundResource(R.drawable.bg_list_item_selected);
        } else {
            convertView.setBackgroundResource(R.drawable.bg_list_item_default);
        }

        return convertView;
    }

    private void styleOpinionBadge(TextView target, Models.InvestmentOpinion opinion) {
        int bgColor;
        int textColor;

        if (opinion == null) {
            bgColor = context.getColor(R.color.bg_hover);
            textColor = context.getColor(R.color.text_primary);
        } else {
            switch (opinion) {
                case STRONG_BUY:
                    bgColor = context.getColor(R.color.strong_buy);
                    textColor = Color.BLACK;
                    break;
                case BUY:
                    bgColor = context.getColor(R.color.buy);
                    textColor = Color.BLACK;
                    break;
                case HOLD:
                    bgColor = context.getColor(R.color.neutral);
                    textColor = Color.BLACK;
                    break;
                case SELL:
                    bgColor = context.getColor(R.color.sell);
                    textColor = Color.WHITE;
                    break;
                default:
                    bgColor = context.getColor(R.color.strong_sell);
                    textColor = Color.WHITE;
                    break;
            }
        }

        GradientDrawable badge = new GradientDrawable();
        badge.setShape(GradientDrawable.RECTANGLE);
        badge.setCornerRadius(999f);
        badge.setColor(bgColor);
        target.setBackground(badge);
        target.setTextColor(textColor);
    }

    static class ViewHolder {
        final TextView tvSymbol;
        final TextView tvName;
        final TextView tvChange;
        final TextView tvPrice;
        final TextView tvScoreValue;
        final ProgressBar progressScore;
        final TextView tvOpinion;

        ViewHolder(View root) {
            tvSymbol = root.findViewById(R.id.tvSymbol);
            tvName = root.findViewById(R.id.tvName);
            tvChange = root.findViewById(R.id.tvChange);
            tvPrice = root.findViewById(R.id.tvPrice);
            tvScoreValue = root.findViewById(R.id.tvScoreValue);
            progressScore = root.findViewById(R.id.progressScore);
            tvOpinion = root.findViewById(R.id.tvOpinion);
        }
    }
}
