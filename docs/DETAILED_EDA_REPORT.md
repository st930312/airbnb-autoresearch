# Detailed Listings（2019 + 2026）配對與 EDA 報告

使用者 2026-12-14 決定：兩版都用、不管時間、重複資訊優先 2026、2019 補缺；不用歷史價格做特徵。原始全列保留，合併全集表保留 price 供未來新訓練/測試集；本次 EDA target 關係只用原始 train，valid/test 只產特徵不碰標籤。Vintage 提醒：2026 欄位含未來狀態（superhost、review 分項、availability 等），2019 欄位為五年前狀態，解讀時須知。

## 1. 來源

- 2026 detailed：listings_2026-09-14.csv.gz，29,918 列 × 90 欄，sha256 `a67bf574e47aa6eb…`，Inside Airbnb CC BY 4.0。
- 2019 detailed：listings_2019-09-13.csv（GitHub oggyluky11/Data 副本，Inside Airbnb 2019-09-13 快照），48,377 列 × 59 欄，sha256 `2293d833af6b16ba…`，CC BY 4.0。

## 2. 與原始 split 配對率

| split | n | 只2026 | 只2019 | 兩者 | 任一 | 都沒有 | 任一配對率 |
|---|---|---|---|---|---|---|---|
| train | 14,531 | 4,991 | 1,668 | 2,547 | 9,206 | 5,325 | 63.4% |
| valid | 3,111 | 1,078 | 326 | 549 | 1,953 | 1,158 | 62.8% |
| test | 3,111 | 1,090 | 371 | 547 | 2,008 | 1,103 | 64.5% |

## 3. 合併全集（未來新 split 規模）

- 2026 29,918 列、2019 48,377 列，id 去重合併 70,664 列（兩年都有 7,631、只2026 22,287、只2019 40,746）。
- 與原始 20,753 列（train+valid+test）重疊 13,167 列；新增 57,497 列，其中有 price 52,859 列，價格中位數 120.0、平均 195.367762、P90 355.0、P99 1231.042（2026 優先、2019 補，僅分布描述，未做特徵）。
- 全集有 price 共 64,595 列，未來可切新 split 的規模約此數；注意價格 vintage 混雜（2026/2019），切分前須決定價格基準年。
- 全集表 detailed_union_all.csv（75 欄，含 price、source_years、in_original_split、original_split）。

## 4. 存續偏誤（train）

matched 9,206 筆價格中位數 125.0、平均 176.123398、P90 300.0；unmatched 5,325 筆中位數 130.0、平均 201.168451、P90 325.0。配不到的房源若價格分布不同，detailed 特徵的增量只適用於 matched 子群，OOF 須分 matched/unmatched 報告。

## 5. 欄位保留/排除

特徵表共 183 欄（id 另計）。保留：物理屬性、amenities 展開、host 屬性、review 分項（正規化 0-5）、booking/availability、description/name 文字旗標、categorical 原欄。排除：
- price/weekly_price/monthly_price/security_deposit/cleaning_fee/extra_people/price_quote_*/estimated_revenue_l365d：價格或價格衍生，使用者否決歷史價格做特徵（price 僅保留在全集表供未來切分）
- listing_url/picture_url/host_url/host_profile_url/host_thumbnail_url/host_picture_url：URL，無特徵價值
- host_id/host_name/host_profile_id：身分識別
- scrape_id/last_scraped/calendar_last_scraped/calendar_updated/source：scrape 中繼資料
- latitude/longitude：原始資料已有，避免座標版本混雜
- host_location/host_about/city/state/country：自由文字/常數，訊號弱

每欄來源分布（2026/2019補/仍缺）見 detailed_eda_stats.json source_distribution。

## 6. 與 log price 關係最強欄位（train，Spearman）

| 欄位 | Spearman | Pearson(log) | MI(nats) | n | train缺值率 | 中位數 |
|---|---|---|---|---|---|---|
| bath_shared | -0.540784 | -0.504858 | 0.18384547962817815 | 7536 | 48.1% | 0.0 |
| accommodates | 0.523791 | 0.509322 | 0.18012089620281252 | 9206 | 36.6% | 2.0 |
| calculated_host_listings_count_private_rooms | -0.468127 | -0.286743 | 0.19119132770294603 | 7538 | 48.1% | 0.0 |
| detailed_beds | 0.421518 | 0.411732 | 0.11141616403134688 | 9109 | 37.3% | 1.0 |
| accommodates_per_bedroom | 0.40292 | 0.281969 | 0.1549579318687953 | 9206 | 36.6% | 1.0 |
| guests_included | 0.358339 | 0.377716 | 0.09502092444898104 | 4215 | 71.0% | 1.0 |
| detailed_bedrooms | 0.340352 | 0.37895 | 0.13620388008862253 | 9197 | 36.7% | 1.0 |
| amen_dishwasher | 0.270868 | 0.259518 | 0.039844495671405494 | 9206 | 36.6% | 0.0 |
| calculated_host_listings_count_entire_homes | 0.258666 | 0.094791 | 0.1213489275191718 | 7538 | 48.1% | 1.0 |
| amen_crib | 0.257893 | 0.265667 | 0.03723723337702514 | 9206 | 36.6% | 0.0 |
| amenities_count | 0.205042 | 0.20801 | 0.05923359187585688 | 9206 | 36.6% | 32.0 |
| amen_pets_allowed | 0.203996 | 0.193851 | 0.025935713753160877 | 9206 | 36.6% | 0.0 |
| review_scores_location_norm | 0.201992 | 0.162841 | 0.04740321979336868 | 9067 | 37.6% | 4.82 |
| amenities_luxury_count | 0.187199 | 0.225296 | 0.02688039353726666 | 9206 | 36.6% | 0.0 |
| amen_tv | 0.17896 | 0.176727 | 0.01950796228909567 | 9206 | 36.6% | 1.0 |
| amen_shampoo | 0.177645 | 0.179728 | 0.021278128842371687 | 9206 | 36.6% | 1.0 |
| bathrooms_num | 0.172042 | 0.266913 | 0.06138423564301456 | 9202 | 36.7% | 1.0 |
| beds_per_accommodates | -0.1709 | -0.135614 | 0.06476772494446147 | 9109 | 37.3% | 0.5 |
| amen_hair_dryer | 0.168042 | 0.157809 | 0.018687869371193634 | 9206 | 36.6% | 1.0 |
| detailed_calculated_host_listings_count | -0.167441 | 0.001813 | 0.07874889628425705 | 7538 | 48.1% | 2.0 |
| amen_high_chair | 0.160939 | 0.167492 | 0.0 | 9206 | 36.6% | 0.0 |
| amen_wine_glasses | 0.155605 | 0.139022 | 0.01573443888462999 | 9206 | 36.6% | 0.0 |
| review_scores_cleanliness_norm | 0.150658 | 0.114797 | 0.037441716350567145 | 9069 | 37.6% | 4.82 |
| amen_patio_balcony | 0.149687 | 0.153556 | 0.013529814371790263 | 9206 | 36.6% | 0.0 |
| amen_self_checkin | 0.14805 | 0.130038 | 0.01590301607764307 | 9206 | 36.6% | 1.0 |
| amen_air_conditioning | 0.147679 | 0.154388 | 0.014039697281865056 | 9206 | 36.6% | 1.0 |
| amen_washer | 0.147492 | 0.153661 | 0.015757172666301437 | 9206 | 36.6% | 0.0 |
| review_scores_rating_norm | 0.146244 | 0.077372 | 0.03869592500724497 | 9068 | 37.6% | 4.83 |
| desc_kw_luxury | 0.145299 | 0.154939 | 0.0 | 9150 | 37.0% | 0.0 |
| amen_elevator | 0.14268 | 0.14929 | 0.013980583735567594 | 9206 | 36.6% | 0.0 |

## 7. Amenities 旗標（覆蓋率與價格中位數差，train）

| 旗標 | 覆蓋率 | n_on | 中位數(有) | 中位數(無) | 差 |
|---|---|---|---|---|---|
| rooftop | 0.0% | 6 | 309.0 | 125.0 | 184.0 |
| sauna | 0.2% | 34 | 262.5 | 125.0 | 137.5 |
| high_chair | 3.0% | 440 | 205.0 | 120.0 | 85.0 |
| crib | 6.7% | 968 | 200.0 | 119.0 | 81.0 |
| doorman | 1.1% | 164 | 205.5 | 125.0 | 80.5 |
| pool | 1.0% | 149 | 199.0 | 125.0 | 74.0 |
| dishwasher | 16.3% | 2,373 | 169.0 | 110.0 | 59.0 |
| sound_system | 4.2% | 606 | 175.0 | 120.0 | 55.0 |
| gym | 3.5% | 513 | 175.0 | 123.0 | 52.0 |
| fireplace | 2.8% | 411 | 175.0 | 124.0 | 51.0 |
| central_ac | 4.0% | 579 | 170.0 | 121.0 | 49.0 |
| building_staff | 3.9% | 573 | 164.0 | 121.0 | 43.0 |
| pets_allowed | 14.1% | 2,052 | 150.0 | 115.0 | 35.0 |
| piano | 1.1% | 158 | 158.5 | 125.0 | 33.5 |
| bbq | 4.6% | 664 | 155.5 | 123.0 | 32.5 |
| tv | 44.4% | 6,458 | 132.0 | 101.0 | 31.0 |
| patio_balcony | 11.6% | 1,692 | 151.0 | 120.0 | 31.0 |
| washer | 15.5% | 2,250 | 150.0 | 120.0 | 30.0 |
| paid_parking | 12.2% | 1,771 | 150.0 | 120.0 | 30.0 |
| hair_dryer | 49.6% | 7,212 | 130.0 | 100.0 | 30.0 |
| essentials | 55.8% | 8,107 | 128.0 | 99.0 | 29.0 |
| elevator | 12.9% | 1,881 | 148.0 | 120.0 | 28.0 |
| dryer | 13.8% | 2,009 | 148.0 | 120.0 | 28.0 |
| shampoo | 42.1% | 6,124 | 134.0 | 107.0 | 27.0 |
| wine_glasses | 19.6% | 2,847 | 144.0 | 117.0 | 27.0 |
| self_checkin | 32.7% | 4,757 | 135.0 | 110.0 | 25.0 |
| smoke_alarm | 59.9% | 8,710 | 125.0 | 100.0 | 25.0 |
| iron | 49.4% | 7,178 | 129.0 | 105.0 | 24.0 |
| ceiling_fan | 5.8% | 847 | 147.0 | 123.0 | 24.0 |
| garden | 3.8% | 545 | 148.0 | 125.0 | 23.0 |
| air_conditioning | 45.4% | 6,602 | 130.0 | 108.0 | 22.0 |
| bathtub | 23.9% | 3,476 | 138.0 | 119.0 | 19.0 |
| private_entrance | 21.0% | 3,057 | 137.0 | 119.0 | 18.0 |
| hot_tub | 1.6% | 235 | 142.0 | 125.0 | 17.0 |
| extra_pillows_blankets | 29.5% | 4,283 | 134.0 | 117.0 | 17.0 |
| body_soap | 21.9% | 3,182 | 135.0 | 119.0 | 16.0 |
| ethernet | 7.0% | 1,015 | 139.0 | 123.0 | 16.0 |
| heating | 59.9% | 8,706 | 125.0 | 110.0 | 15.0 |
| oven | 35.9% | 5,219 | 130.0 | 115.0 | 15.0 |
| dining_table | 20.8% | 3,023 | 135.0 | 120.0 | 15.0 |
| room_darkening_shades | 18.0% | 2,615 | 134.0 | 120.0 | 14.0 |
| kitchen | 56.6% | 8,220 | 125.0 | 112.0 | 13.0 |
| lockbox | 15.4% | 2,234 | 133.0 | 120.0 | 13.0 |
| bed_linens | 41.7% | 6,065 | 128.0 | 115.0 | 13.0 |
| stove | 38.8% | 5,634 | 129.0 | 117.0 | 12.0 |
| window_ac | 11.4% | 1,662 | 114.0 | 125.0 | -11.0 |
| backyard | 5.3% | 770 | 135.0 | 125.0 | 10.0 |
| carbon_monoxide | 54.7% | 7,942 | 125.0 | 115.0 | 10.0 |
| first_aid | 29.2% | 4,237 | 130.0 | 120.0 | 10.0 |
| fire_extinguisher | 33.9% | 4,919 | 130.0 | 120.0 | 10.0 |
| cleaning_products | 24.3% | 3,531 | 130.0 | 120.0 | 10.0 |
| dedicated_workspace | 31.0% | 4,504 | 129.0 | 120.0 | 9.0 |
| smart_lock | 5.3% | 775 | 134.0 | 125.0 | 9.0 |
| coffee_maker | 31.7% | 4,613 | 129.0 | 120.0 | 9.0 |
| breakfast | 2.6% | 375 | 133.0 | 125.0 | 8.0 |
| luggage_dropoff | 20.2% | 2,941 | 129.0 | 122.0 | 7.0 |
| pocket_wifi | 1.4% | 203 | 131.0 | 125.0 | 6.0 |
| wifi | 58.4% | 8,481 | 125.0 | 130.0 | -5.0 |
| refrigerator | 47.0% | 6,835 | 125.0 | 120.0 | 5.0 |
| hangers | 54.0% | 7,852 | 125.0 | 120.0 | 5.0 |
| hot_water | 53.4% | 7,764 | 125.0 | 120.0 | 5.0 |
| free_parking | 7.5% | 1,097 | 127.0 | 125.0 | 2.0 |
| keypad | 8.1% | 1,176 | 125.0 | 125.0 | 0.0 |
| microwave | 40.5% | 5,883 | 125.0 | 125.0 | 0.0 |
| long_term_stays | 30.8% | 4,480 | 125.0 | 125.0 | 0.0 |
| portable_fan | 8.7% | 1,257 | 125.0 | 125.0 | 0.0 |
| desk | 0.0% | 0 | None | 125.0 | None |

## 8. 家族潛力與 OOF 建議分組

- physical：9 欄，max |Spearman| 0.540784，mean 0.328473
- amenities：69 欄，max |Spearman| 0.270868，mean 0.093027
- review_scores：9 欄，max |Spearman| 0.201992，mean 0.111716
- host：9 欄，max |Spearman| 0.167441，mean 0.074118
- text：51 欄，max |Spearman| 0.145299，mean 0.052804
- booking：11 欄，max |Spearman| 0.098748，mean 0.053473

建議 OOF 分組依序：physical、amenities、review_scores、host、booking、text；每組對主 base 做 train grouped OOF 配對，並分 matched/unmatched 報告。單變量強度不等於增量（外部環境特徵前例），須配對判定。

## 9. 復現

```
~/workspace/airbnb-autoresearch-venv/bin/python external_features/scripts/detailed_eda.py --base ~/workspace/airbnb-autoresearch-prepared
```
環境 Python 3.12.3、pandas 3.1.2、numpy 2.5.5、scipy 1.18.1；seed 42；MI 為分位分箱 20 箱 plug-in（同 external_eda）。
- detailed_features_train.csv：14,531 列 × 184 欄，sha256 `944117c12ff5daa3…`
- detailed_features_valid.csv：3,111 列 × 184 欄，sha256 `20cafce375b53423…`
- detailed_features_test.csv：3,111 列 × 184 欄，sha256 `78c7ecbcbc6dc732…`
