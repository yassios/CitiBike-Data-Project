# Citi Bike live station availability

Use the Fabric Real-Time Dashboard to see which NYC stations need attention now and where shortages recur. The queries use the GBFS 1.1 pilot tables `gbfs_station_status_raw` and `gbfs_station_information_raw` in the `eventhouse-citybike` KQL database. Both tables need `last_updated` as a UTC `datetime` and an intact `data.stations` array. The NYC scope follows [the pilot's region mapping](DATA_SOURCES.md#gbfs-streaming-pilot).

## Set up the shared query

1. In the tile editor, confirm that **Data** shows `eventhouse-citybike` and both GBFS tables.
2. Open **Base queries** and add a query with variable name `_station_observations`. If needed, return to the dashboard and open **Manage → Base queries** in Editing mode.
3. Select the same KQL data source, paste [03_dashboard_station_observations.kql](../queries/03_dashboard_station_observations.kql), and save the base query. The tile files refer to it as `['_station_observations']`.

[Fabric dashboard editing](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-real-time-create) · [Base query reference syntax](https://learn.microsoft.com/en-us/azure/data-explorer/base-query)

## Add the dashboard tiles

For each row below, open a tile, paste the linked query in the **Query editor**, select **Run**, then use **Show Results** to check the output. Open **Visual setup**, choose the visual and fields, set the title, and select **Apply**. Return to the dashboard to add the next tile. Save the dashboard after arranging the tiles.

| Tile | Query | Visual setup |
| --- | --- | --- |
| Live critical stations | [09 · Live critical stations](../queries/09_dashboard_live_critical_stations.kql) | **Stat**. The single value `live_critical_stations` counts stations with either shortage once, including stations with both. |
| Separate counts for zero bikes and zero docks | [04 · Live KPIs](../queries/04_dashboard_live_kpis.kql) | **Multi Stat**. Set Label to `metric` and Value to `station_count`. |
| Feed freshness | [08 · Feed freshness](../queries/08_dashboard_feed_freshness.kql) | **Table**. Keep the snapshot timestamp, feed age, fresh report count, and status. Put it next to the KPIs. |
| Shortages over the last hour | [06 · Five-minute trend](../queries/06_dashboard_shortage_trend.kql) | **Time chart**. Set X to `bucket` and Y to `stations_without_bikes` and `stations_without_docks`. Give this tile most of the middle row. |
| Top 10 stations by shortage rate in the last 24 hours | [07 · Recurring shortages](../queries/07_dashboard_recurring_shortages.kql) | **Bar chart**. Use `station` as the category and `no_bike_pct` and `no_dock_pct` as the measures. Use grouped bars. In **Show Results**, check `rental_observations` and `return_observations` before interpreting the rates. Duplicate as a **Table** if the observation counts should be visible on the dashboard. |
| Stations with a current shortage | [05 · Current shortage stations](../queries/05_dashboard_current_shortage_stations.kql) | **Table**. Lead with `station_name`, `shortage`, `bikes_available`, and `docks_available`. Keep `reported_at` visible. Put the table below the charts. |

[Fabric visuals](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-supported-visuals) · [Multi Stat fields](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-visuals)

## KPI 5 · Station availability

1. Paste [10 · Station availability KPI](../queries/10_dashboard_station_availability_kpi.kql) into a new tile and select **Run**.
2. In **Visual setup**, choose **Multi Stat**. Set **Label column** to `status` and **Value column** to `station_count`. Use a horizontal layout with three slots.
3. Under **Conditional formatting**, select **Show → Add rule**. Add three **Color by condition** rules on `status`: equals `Green` → Green, equals `Yellow` → Yellow, and equals `Red` → Red. Select **Apply** and save.

Green means both counts are at least 3. Yellow means the lower count is 1 or 2. Red means at least one count is 0. KPI 5 uses fresh reports from installed NYC stations open for both rentals and returns, with valid counts for both. It returns blank values when no stations qualify. The **Live critical stations** tile can also count a shortage at a station open for just one service, so the two red counts can differ.

[Fabric conditional formatting](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-conditional-formatting)

## Station availability gauge

Add a new tile with [11 · Station availability gauge](../queries/11_dashboard_station_availability_gauge.kql). Choose **KPI → Gauge** and set **Data** to `minimum_availability`. Set the threshold direction to **Lower is worse**, the critical cutoff to **0.5**, and the warning cutoff to **2.5**. The integer count is red at 0, yellow at 1 or 2, and green at 3 or more. The half-step cutoffs avoid ambiguity at the boundaries.

The default gauge shows the lowest bike or dock count across all fresh NYC stations open for both services. A single empty station can turn the gauge red. To monitor one station, set `selected_station_id` to its exact ID, or replace the empty string with a single-selection dashboard parameter that returns a station ID. The gauge returns a blank value when no selected station has a fresh eligible report.

[Configure a Fabric KPI Gauge](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-visuals-customize#kpi-visualization)

## Map stations that need attention

1. Add a tile and paste [05 · Current shortage stations](../queries/05_dashboard_current_shortage_stations.kql). Append these lines to keep valid coordinates and put the shortage type in the station label.

   ```kusto
   | where longitude between (-180.0 .. 180.0) and latitude between (-90.0 .. 90.0)
   | extend map_label = strcat(station_name, " — ", shortage)
   ```

2. Select **Run**, then **Visual setup → Map**. Set **Define location by** to **Latitude and longitude**, **Latitude column** to `latitude`, **Longitude column** to `longitude`, and **Label column** to `map_label`.
3. Title the tile **Stations that need attention**, select **Apply**, and save the dashboard. If no pins appear, check **Show Results** and **Feed freshness**. The map uses the same five-minute freshness threshold as the live shortage table.

[Microsoft's Real-Time Dashboard map tutorial](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/tutorial-6-create-dashboard)

## Add filters

- For the shortage trend, replace the first two lines of query 06 with `let from_time = max_of(_startTime, ago(24h));` and `let to_time = min_of(_endTime, now());`. The built-in **Time range** filter then controls the chart. Start with **Last 1 hour**. The shared query covers a rolling 24 hours.
- For the current station table, add a **Free text** dashboard parameter with label **Station**, variable `_station_filter`, type **String**, and no default. In query 05, insert `| where isempty(_station_filter) or station_name contains _station_filter or station_id == _station_filter` before `| project`. Leave the station filter empty when comparing the table to the network-wide KPIs.

[Fabric dashboard parameters](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-parameters)

## Interpret and check the dashboard

- The live tiles use the newest publisher snapshot. Live counts require a feed and station report within five minutes of the query time. A bike shortage requires an installed station that allows rentals. A dock shortage requires an installed station that accepts returns. Blank counts mean there were no eligible observations for that measure. A zero means eligible stations were observed and none met the shortage condition. If the table is empty, check freshness before interpreting it.
- To reconcile **Live critical stations**, compare it with the row count of **Current shortage stations** using the same snapshot and an empty station filter. The trend samples each station in five-minute buckets, so its last bucket can contain older observations than the live card.
- The trend and ranking use one observation per station per five-minute bucket. A station report is eligible when it is at most five minutes older than the corresponding publisher snapshot. The chart query returns null shortage counts where no eligible observations exist. Partial buckets at the ends of the selected period may have lower coverage. The ranking divides shortage buckets by valid buckets separately for rentals and returns. It ranks by the worse of those two rates. A high rate based on very few observations needs additional evidence.
- In **Manage → Refresh settings**, enable **Live refresh** and start with a one-minute limit if available, matching the pilot polling interval. Select **Update** manually when testing an ingestion outage. For visuals that detect new data, ingestion-triggered refresh alone can leave the previously rendered freshness result on screen during an outage.
- Compare a named station's bike and dock counts with the latest raw snapshot. Verify that the current table reconciles with each KPI by counting its two shortage types, including rows with both. Compare using the same snapshot and an empty station filter. Check an older or paused feed by manually refreshing and confirming that **Feed freshness** reports **Stale feed**, the KPI counts are blank, and the current station table has no rows.

[Fabric live refresh behavior](https://learn.microsoft.com/en-us/fabric/real-time-intelligence/dashboard-live-refresh)

The five-minute freshness rule is a working threshold. The query files and setup guide are implemented. Execution against the workspace tables and dashboard display still need verification.
