# Data ingestion

`quant_finance.data_ingestion` fetches market data with caching in DuckDB, rate limiting and retries with exponential backoff. Its usage guide is `src/quant_finance/data_ingestion/README.md`. This page is the API reference for the classes the package exports.

For your own Streamlit app, `quant_finance.data_ingestion.streamlit_helpers` wraps the fetchers in Streamlit's cache. The apps in this repository that show live data use `quant_finance.rates` instead.

## Fetchers

::: quant_finance.data_ingestion.EquityFetcher

::: quant_finance.data_ingestion.OptionsFetcher

::: quant_finance.data_ingestion.FixedIncomeFetcher

## Snapshots

Yahoo Finance only shows an option chain as it is now. `snapshot` saves every expiry to Parquet so that a history builds up.

::: quant_finance.data_ingestion.snapshot

## OptionsDX history

Past option chains cannot be fetched from Yahoo Finance. `optionsdx` converts a zip of [OptionsDX](https://www.optionsdx.com) end-of-day files to Parquet.

::: quant_finance.data_ingestion.optionsdx

## Cache

::: quant_finance.data_ingestion.DuckDBCache

::: quant_finance.data_ingestion.CacheManager

## Configuration

::: quant_finance.data_ingestion.DataIngestionConfig
