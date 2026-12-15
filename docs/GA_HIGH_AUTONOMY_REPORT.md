# 高自主 GA 外圈 + 內圈 TPE 報告

使用者 2026-12-14 批准。硬線：不用 price/歷史價格做特徵、搜尋與定案不碰 test（test 僅於 OOF 定案後經使用者 2026-12-15 11:52 授權報告 top 5，見效度提醒）、維持 CatBoost。其餘 agent 自由提案 pipeline。

預算（修正版總 30 小時）：外圈上限 12 小時/12 代/192 個體，內圈 12 小時/150 次有效 trial，OOF 複核 3 小時，報告預留 3 小時。

外圈截止原因：outer wall clock 12h；評估個體 176 個。

## 每代最佳演進

| 代 | 最佳整體 MAE | 最佳高價 MAE | 累計個體 |
|---|---|---|---|
| 0 | 51.0365 | 151.3751 | 16 |
| 1 | 50.9777 | 150.3470 | 32 |
| 2 | 50.9777 | 142.2577 | 48 |
| 3 | 50.9777 | 138.4929 | 64 |
| 4 | 50.9777 | 138.4929 | 80 |
| 5 | 50.9777 | 133.5239 | 96 |
| 6 | 50.8690 | 133.5239 | 112 |
| 7 | 50.8690 | 133.5239 | 128 |
| 8 | 50.7303 | 133.5239 | 144 |
| 9 | 50.7303 | 133.5239 | 160 |
| 10 | 50.7303 | 132.5801 | 176 |

## Pareto 前緣

| 個體 | 代 | 整體 | 高價 | RMSE | R2 | 想法 |
|---|---|---|---|---|---|---|
| g4_i11 | 4 | 54.3646 | 142.1034 | 139.81 | 0.4889 | crossover/mutation of g3_i1+g2_i11: extra=[] target=raw_clip999 weight=clip_tail prune=None area=None blend=0 |
| g5_i7 | 5 | 56.3671 | 133.5239 | 138.03 | 0.5018 | crossover/mutation of g4_i13+g3_i5: extra=[] target=raw_clip999 weight=high3 prune=drop_text_kw area=all blend=0 |
| g6_i1 | 6 | 50.8690 | 152.6246 | 130.30 | 0.5561 | crossover/mutation of g3_i14+g4_i7: extra=['coord'] target=log1p weight=none prune=None area=None blend=0 |
| g6_i6 | 6 | 51.6069 | 143.1661 | 130.49 | 0.5548 | crossover/mutation of g4_i5+g3_i14: extra=['coord'] target=log1p weight=high3 prune=drop_sparse area=None blend=0 |
| g7_i6 | 7 | 51.4004 | 146.7206 | 130.63 | 0.5538 | crossover/mutation of g6_i6+g6_i1: extra=['coord'] target=log1p weight=high2 prune=drop_sparse area=None blend=0 |
| g7_i9 | 7 | 54.5329 | 141.8223 | 136.53 | 0.5126 | crossover/mutation of g5_i11+g6_i6: extra=['coord'] target=raw_clip999 weight=high2 prune=drop_sparse area=all blend=0.2 |
| g7_i10 | 7 | 51.2035 | 148.7205 | 131.48 | 0.5480 | crossover/mutation of g6_i1+g5_i11: extra=['coord'] target=log1p weight=high2 prune=None area=None blend=0 |
| g8_i0 | 8 | 55.7309 | 137.4564 | 137.76 | 0.5038 | crossover/mutation of g3_i4+g3_i5: extra=[] target=raw_clip999 weight=high2 prune=None area=all blend=0 |
| g8_i12 | 8 | 50.7303 | 152.7834 | 131.44 | 0.5482 | crossover/mutation of g6_i4+g7_i10: extra=['coord'] target=log1p weight=log prune=None area=None blend=0.3 |
| g10_i2 | 10 | 55.9247 | 137.3856 | 138.25 | 0.5002 | crossover/mutation of g8_i0+g9_i4: extra=[] target=raw_clip999 weight=high2 prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g10_i5 | 10 | 56.0366 | 134.7271 | 137.34 | 0.5068 | crossover/mutation of g5_i7+g6_i1: extra=['coord'] target=raw_clip999 weight=high3 prune=None area=None blend=0 |
| g10_i12 | 10 | 55.0967 | 138.9394 | 138.78 | 0.4964 | crossover/mutation of g4_i11+g6_i6: extra=['name_mine'] target=raw_clip999 weight=clip_tail prune=None area=None blend=0 |
| g10_i15 | 10 | 58.1460 | 132.5801 | 138.30 | 0.4999 | crossover/mutation of g3_i5+g9_i4: extra=[] target=raw_clip999 weight=high3 prune=drop_amen_flags area=['restaurants', 'employment', 'landmark'] blend=0 |

## 全部個體（依整體 MAE）

| 個體 | 代 | 整體 | 高價 | RMSE | R2 | 想法 |
|---|---|---|---|---|---|---|
| g8_i12 | 8 | 50.7303 | 152.7834 | 131.44 | 0.5482 | crossover/mutation of g6_i4+g7_i10: extra=['coord'] target=log1p weight=log prune=None area=None blend=0.3 |
| g6_i1 | 6 | 50.8690 | 152.6246 | 130.30 | 0.5561 | crossover/mutation of g3_i14+g4_i7: extra=['coord'] target=log1p weight=none prune=None area=None blend=0 |
| g10_i4 | 10 | 50.9286 | 158.6472 | 132.42 | 0.5415 | crossover/mutation of g6_i4+g4_i11: extra=[] target=log1p weight=matched15 prune=None area=None blend=0 |
| g10_i1 | 10 | 50.9648 | 154.1080 | 129.00 | 0.5649 | crossover/mutation of g6_i6+g6_i1: extra=['coord'] target=log1p weight=log prune=None area=None blend=0 |
| g6_i4 | 6 | 50.9760 | 156.8365 | 131.15 | 0.5502 | crossover/mutation of area_readd+g5_i12: extra=[] target=log1p weight=log prune=None area=None blend=0.0 |
| g1_i13 | 1 | 50.9777 | 157.2429 | 131.27 | 0.5494 | crossover/mutation of coord_kmeans+weight_log: extra=['coord'] target=log1p weight=log prune=None area=None blend=0 |
| g8_i9 | 8 | 50.9920 | 156.7029 | 131.81 | 0.5457 | crossover/mutation of g6_i4+g5_i7: extra=[] target=log1p weight=log prune=drop_text_kw area=all blend=0.2 |
| g7_i8 | 7 | 51.0165 | 157.0360 | 132.17 | 0.5432 | crossover/mutation of g5_i12+g6_i10: extra=['coord'] target=log1p weight=log prune=None area=None blend=0 |
| g3_i2 | 3 | 51.0206 | 156.5027 | 130.77 | 0.5528 | crossover/mutation of g1_i13+coord_kmeans: extra=['coord'] target=log1p weight=log prune=drop_sparse area=None blend=0 |
| g8_i4 | 8 | 51.0252 | 153.2787 | 129.71 | 0.5601 | crossover/mutation of g3_i2+g7_i8: extra=['coord'] target=log1p weight=log prune=drop_sparse area=None blend=0 |
| g5_i12 | 5 | 51.0362 | 157.6015 | 132.43 | 0.5414 | crossover/mutation of g1_i13+g3_i7: extra=['coord'] target=log1p weight=log prune=None area=None blend=0.2 |
| weight_log | 0 | 51.0365 | 156.3232 | 130.48 | 0.5548 | log-price sample weight |
| g3_i10 | 3 | 51.0365 | 156.3232 | 130.48 | 0.5548 | crossover/mutation of g2_i11+g1_i10: extra=[] target=log1p weight=log prune=None area=None blend=0.0 |
| coord_kmeans | 0 | 51.0395 | 157.1834 | 132.65 | 0.5399 | coordinate centres + kmeans32 clusters |
| g8_i1 | 8 | 51.0468 | 159.9523 | 131.80 | 0.5457 | crossover/mutation of g3_i2+g3_i2: extra=['coord'] target=log1p weight=log prune=drop_sparse area=None blend=0 |
| g6_i9 | 6 | 51.0509 | 153.3562 | 130.58 | 0.5541 | crossover/mutation of g1_i13+g4_i7: extra=['coord'] target=log1p weight=high15 prune=None area=None blend=0 |
| g1_i5 | 1 | 51.0511 | 157.0717 | 130.82 | 0.5525 | crossover/mutation of weight_log+weight_log: extra=[] target=log1p weight=log prune=None area=None blend=0.2 |
| g3_i15 | 3 | 51.0513 | 158.9873 | 133.15 | 0.5364 | crossover/mutation of coord_kmeans+g2_i11: extra=['coord'] target=log1p weight=none prune=None area=None blend=0 |
| g9_i2 | 9 | 51.0704 | 157.6709 | 130.26 | 0.5563 | crossover/mutation of g7_i6+g8_i9: extra=[] target=log1p weight=log prune=drop_sparse area=None blend=0.1 |
| g4_i10 | 4 | 51.1028 | 159.8628 | 132.58 | 0.5404 | crossover/mutation of coord_kmeans+g3_i1: extra=['coord', 'missing_pattern'] target=log1p weight=none prune=drop_text_kw area=None blend=0 |
| g4_i3 | 4 | 51.1040 | 156.2592 | 129.14 | 0.5639 | crossover/mutation of g1_i1+weight_log: extra=[] target=log1p weight=log prune=None area=None blend=0 |
| g9_i13 | 9 | 51.1067 | 156.9387 | 132.55 | 0.5406 | crossover/mutation of g1_i13+g8_i9: extra=[] target=log1p weight=log prune=drop_text_kw area=all blend=0.2 |
| g3_i6 | 3 | 51.1126 | 158.3426 | 130.80 | 0.5526 | crossover/mutation of g2_i11+g1_i5: extra=[] target=log1p weight=matched15 prune=None area=None blend=0 |
| g5_i5 | 5 | 51.1216 | 157.9174 | 131.23 | 0.5497 | crossover/mutation of g2_i11+weight_log: extra=[] target=log1p weight=log prune=None area=None blend=0.4 |
| baseline_retained | 0 | 51.1315 | 157.3923 | 132.37 | 0.5418 | retained five families, t22 params (reference) |
| g8_i3 | 8 | 51.1390 | 158.3137 | 130.82 | 0.5525 | crossover/mutation of g6_i4+g1_i13: extra=[] target=log1p weight=unmatched2 prune=None area=None blend=0.0 |
| area_readd | 0 | 51.1394 | 154.9680 | 132.69 | 0.5396 | re-add area external families on detailed base |
| g4_i5 | 4 | 51.1492 | 153.3951 | 129.84 | 0.5592 | crossover/mutation of g3_i2+g3_i2: extra=['coord'] target=log1p weight=log prune=drop_sparse area=None blend=0 |
| g9_i7 | 9 | 51.1556 | 156.7208 | 133.23 | 0.5359 | crossover/mutation of g6_i1+g7_i0: extra=[] target=log1p weight=none prune=None area=all blend=0.2 |
| g2_i11 | 2 | 51.1828 | 153.2554 | 129.57 | 0.5610 | crossover/mutation of coord_kmeans+weight_high2: extra=[] target=log1p weight=log prune=None area=None blend=0 |
| g1_i14 | 1 | 51.1838 | 155.5822 | 132.81 | 0.5388 | crossover/mutation of weight_log+baseline_retained: extra=['physical_ratios'] target=log1p weight=log prune=None area=all blend=0 |
| blend_unmatched | 0 | 51.1859 | 158.3566 | 132.66 | 0.5398 | blend 25% base model for unmatched |
| g7_i10 | 7 | 51.2035 | 148.7205 | 131.48 | 0.5480 | crossover/mutation of g6_i1+g5_i11: extra=['coord'] target=log1p weight=high2 prune=None area=None blend=0 |
| g3_i0 | 3 | 51.2036 | 156.9130 | 131.71 | 0.5464 | crossover/mutation of coord_kmeans+g1_i13: extra=['coord'] target=log1p weight=log prune=None area=None blend=0 |
| name_mine | 0 | 51.2117 | 158.6076 | 131.15 | 0.5502 | name keyword mining |
| g1_i15 | 1 | 51.2188 | 156.7032 | 132.18 | 0.5431 | crossover/mutation of blend_unmatched+baseline_retained: extra=[] target=log1p weight=none prune=None area=None blend=0.25 |
| g1_i8 | 1 | 51.2192 | 160.3773 | 132.33 | 0.5421 | crossover/mutation of coord_kmeans+weight_log: extra=['coord'] target=log1p weight=none prune=drop_text_kw area=None blend=0 |
| g9_i3 | 9 | 51.2266 | 157.4661 | 133.35 | 0.5350 | crossover/mutation of g7_i10+g8_i9: extra=['coord', 'review_mine'] target=log1p weight=log prune=None area=None blend=0 |
| g2_i10 | 2 | 51.2356 | 157.1495 | 133.47 | 0.5342 | crossover/mutation of g1_i2+g1_i10: extra=[] target=log1p weight=none prune=None area=all blend=0.25 |
| g3_i3 | 3 | 51.2537 | 160.4944 | 131.06 | 0.5509 | crossover/mutation of weight_log+area_readd: extra=['name_hash'] target=log1p weight=none prune=None area=None blend=0.4 |
| g4_i12 | 4 | 51.2551 | 158.4985 | 133.60 | 0.5332 | crossover/mutation of weight_log+g3_i2: extra=[] target=log1p weight=none prune=drop_text_kw area=all blend=0 |
| g3_i14 | 3 | 51.2856 | 152.4158 | 131.31 | 0.5492 | crossover/mutation of coord_kmeans+weight_high2: extra=['coord'] target=log1p weight=none prune=None area=None blend=0 |
| g8_i11 | 8 | 51.2927 | 151.7503 | 132.20 | 0.5430 | crossover/mutation of g7_i10+g3_i4: extra=['coord'] target=log1p weight=high2 prune=None area=None blend=0 |
| g4_i2 | 4 | 51.2946 | 156.9216 | 132.12 | 0.5436 | crossover/mutation of weight_log+g3_i5: extra=[] target=log1p weight=log prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g1_i7 | 1 | 51.3024 | 159.0473 | 131.76 | 0.5461 | crossover/mutation of weight_log+blend_unmatched: extra=['review_mine'] target=log1p weight=none prune=None area=None blend=0 |
| g2_i8 | 2 | 51.3035 | 158.5471 | 131.97 | 0.5446 | crossover/mutation of g1_i5+area_readd: extra=[] target=log1p weight=none prune=drop_sparse area=None blend=0.2 |
| prune_sparse | 0 | 51.3067 | 158.0510 | 131.74 | 0.5462 | drop sparse/constant cols |
| g2_i4 | 2 | 51.3249 | 159.9979 | 130.83 | 0.5524 | crossover/mutation of g1_i13+area_readd: extra=['coord'] target=log1p weight=none prune=drop_sparse area=None blend=0 |
| g10_i11 | 10 | 51.3363 | 159.3536 | 133.18 | 0.5362 | crossover/mutation of g8_i9+g7_i6: extra=['property_type'] target=log1p weight=log prune=drop_text_kw area=all blend=0 |
| g6_i7 | 6 | 51.3458 | 156.9354 | 132.11 | 0.5437 | crossover/mutation of g3_i4+g4_i5: extra=['review_mine'] target=log1p weight=log prune=None area=all blend=0 |
| g8_i6 | 8 | 51.3461 | 157.0437 | 132.64 | 0.5400 | crossover/mutation of g3_i2+g3_i2: extra=['amenity_scores', 'coord'] target=log1p weight=log prune=drop_sparse area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| detailed_extra | 0 | 51.3505 | 160.0015 | 131.12 | 0.5505 | all remaining numeric detailed cols + property type |
| g2_i7 | 2 | 51.3548 | 159.1167 | 133.23 | 0.5359 | crossover/mutation of g1_i10+g1_i5: extra=[] target=log_clip2000 weight=log prune=None area=None blend=0.2 |
| g10_i10 | 10 | 51.3635 | 154.0389 | 133.88 | 0.5313 | crossover/mutation of g6_i4+g7_i10: extra=[] target=log1p weight=high2 prune=None area=None blend=0.0 |
| g8_i8 | 8 | 51.3639 | 157.6358 | 133.05 | 0.5371 | crossover/mutation of g3_i5+g7_i9: extra=[] target=log_clip2000 weight=log prune=drop_text_kw area=all blend=0 |
| g1_i9 | 1 | 51.3765 | 158.6495 | 132.22 | 0.5429 | crossover/mutation of baseline_retained+baseline_retained: extra=[] target=log1p weight=none prune=drop_sparse area=None blend=0.1 |
| g1_i2 | 1 | 51.3793 | 152.5955 | 132.65 | 0.5399 | crossover/mutation of area_readd+blend_unmatched: extra=[] target=log1p weight=none prune=None area=all blend=0.25 |
| cond_impute_miss | 0 | 51.3861 | 157.3600 | 132.24 | 0.5427 | conditional impute + missing pattern |
| g4_i6 | 4 | 51.3943 | 153.6653 | 131.38 | 0.5487 | crossover/mutation of g3_i14+g2_i2: extra=[] target=log1p weight=none prune=None area=None blend=0.3 |
| g5_i2 | 5 | 51.3966 | 156.9605 | 131.05 | 0.5510 | crossover/mutation of g2_i2+g4_i13: extra=['name_hash'] target=log1p weight=log prune=None area=None blend=0 |
| g8_i5 | 8 | 51.3970 | 158.4234 | 131.12 | 0.5504 | crossover/mutation of g3_i5+g7_i8: extra=[] target=log1p weight=log prune=drop_text_kw area=['restaurants', 'employment', 'landmark'] blend=0.2 |
| g1_i1 | 1 | 51.3997 | 150.3470 | 131.32 | 0.5491 | crossover/mutation of baseline_retained+weight_high2: extra=[] target=log1p weight=high2 prune=None area=None blend=0 |
| g7_i6 | 7 | 51.4004 | 146.7206 | 130.63 | 0.5538 | crossover/mutation of g6_i6+g6_i1: extra=['coord'] target=log1p weight=high2 prune=drop_sparse area=None blend=0 |
| g6_i13 | 6 | 51.4070 | 155.5465 | 131.15 | 0.5503 | crossover/mutation of g3_i2+g3_i2: extra=['coord'] target=log1p weight=log prune=drop_sparse area=all blend=0.0 |
| review_back | 0 | 51.4105 | 159.3398 | 132.21 | 0.5429 | add review_scores family back |
| g1_i10 | 1 | 51.4305 | 150.5212 | 132.30 | 0.5423 | crossover/mutation of weight_high2+area_readd: extra=['review_mine'] target=log1p weight=high2 prune=None area=all blend=0.0 |
| g3_i8 | 3 | 51.4377 | 152.6584 | 132.16 | 0.5433 | crossover/mutation of g1_i13+baseline_retained: extra=[] target=log1p weight=none prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g6_i10 | 6 | 51.4855 | 148.4870 | 132.74 | 0.5393 | crossover/mutation of g3_i14+g3_i5: extra=['coord'] target=log1p weight=high2 prune=drop_text_kw area=None blend=0 |
| g2_i15 | 2 | 51.4998 | 158.8420 | 133.72 | 0.5324 | crossover/mutation of coord_kmeans+g1_i5: extra=['coord'] target=log1p weight=none prune=drop_amen_flags area=None blend=0.2 |
| prune_amen | 0 | 51.5143 | 159.4283 | 131.23 | 0.5497 | drop 67 amenity flags, keep scores |
| g5_i8 | 5 | 51.5161 | 156.7095 | 139.61 | 0.4904 | crossover/mutation of g3_i2+g4_i3: extra=['coord', 'stay_mine'] target=log_clip999 weight=log prune=drop_sparse area=None blend=0 |
| g7_i4 | 7 | 51.5226 | 157.5543 | 134.06 | 0.5300 | crossover/mutation of g6_i4+g6_i4: extra=[] target=log1p weight=log prune=drop_amen_flags area=None blend=0.0 |
| weight_high2 | 0 | 51.5282 | 151.3751 | 131.07 | 0.5508 | high-price sample weight x2 |
| g6_i0 | 6 | 51.5636 | 157.5946 | 130.89 | 0.5520 | crossover/mutation of g3_i7+area_readd: extra=[] target=log1p weight=none prune=None area=all blend=0 |
| g6_i8 | 6 | 51.5717 | 147.2685 | 131.47 | 0.5480 | crossover/mutation of g4_i7+g5_i12: extra=['coord'] target=log1p weight=high3 prune=None area=None blend=0.0 |
| g3_i13 | 3 | 51.5845 | 153.4533 | 132.69 | 0.5396 | crossover/mutation of weight_high2+g1_i11: extra=[] target=log1p weight=high2 prune=None area=None blend=0.2 |
| g5_i10 | 5 | 51.5890 | 154.0468 | 130.87 | 0.5521 | crossover/mutation of g2_i11+g3_i10: extra=[] target=log1p weight=log prune=None area=None blend=0.0 |
| g6_i6 | 6 | 51.6069 | 143.1661 | 130.49 | 0.5548 | crossover/mutation of g4_i5+g3_i14: extra=['coord'] target=log1p weight=high3 prune=drop_sparse area=None blend=0 |
| g3_i12 | 3 | 51.6081 | 154.0892 | 132.92 | 0.5380 | crossover/mutation of g1_i1+g1_i10: extra=[] target=log1p weight=high2 prune=None area=None blend=0.3 |
| g7_i2 | 7 | 51.6347 | 152.3036 | 133.39 | 0.5348 | crossover/mutation of g1_i1+g3_i4: extra=[] target=log1p weight=high2 prune=drop_sparse area=all blend=0 |
| g4_i4 | 4 | 51.6417 | 152.1056 | 131.24 | 0.5496 | crossover/mutation of g1_i13+g2_i11: extra=[] target=log1p weight=high2 prune=None area=None blend=0 |
| g5_i9 | 5 | 51.6430 | 149.7750 | 133.83 | 0.5317 | crossover/mutation of weight_log+g3_i7: extra=[] target=log1p weight=high3 prune=None area=all blend=0.2 |
| g2_i14 | 2 | 51.6548 | 161.5053 | 132.61 | 0.5402 | crossover/mutation of g1_i2+g1_i5: extra=[] target=log1p weight=log prune=drop_text_kw area=None blend=0.2 |
| g2_i9 | 2 | 51.6603 | 159.1693 | 133.21 | 0.5360 | crossover/mutation of area_readd+g1_i10: extra=['coord'] target=log1p weight=none prune=drop_amen_flags area=all blend=0 |
| g5_i0 | 5 | 51.6632 | 154.4799 | 132.28 | 0.5424 | crossover/mutation of g4_i7+weight_log: extra=['coord'] target=log1p weight=log prune=None area=None blend=0.3 |
| g2_i6 | 2 | 51.6643 | 153.2296 | 131.76 | 0.5460 | crossover/mutation of weight_high2+baseline_retained: extra=[] target=log1p weight=high2 prune=None area=None blend=0 |
| g4_i8 | 4 | 51.6917 | 159.2938 | 131.16 | 0.5502 | crossover/mutation of g3_i10+coord_kmeans: extra=[] target=log1p weight=log prune=drop_text_kw area=None blend=0.0 |
| g4_i15 | 4 | 51.6924 | 161.0165 | 132.61 | 0.5402 | crossover/mutation of g3_i1+g3_i14: extra=[] target=log1p weight=none prune=drop_amen_flags area=None blend=0 |
| g10_i0 | 10 | 51.6953 | 160.8294 | 134.02 | 0.5304 | crossover/mutation of g1_i13+g3_i5: extra=[] target=log1p weight=matched15 prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g5_i1 | 5 | 51.7005 | 160.2090 | 133.81 | 0.5318 | crossover/mutation of weight_log+g3_i2: extra=[] target=log1p weight=log prune=None area=None blend=0.3 |
| g1_i0 | 1 | 51.7077 | 161.9316 | 134.57 | 0.5265 | crossover/mutation of weight_log+coord_kmeans: extra=['coord'] target=log1p weight=none prune=None area=None blend=0.4 |
| g2_i0 | 2 | 51.7123 | 160.6841 | 133.10 | 0.5367 | crossover/mutation of weight_high2+g1_i5: extra=[] target=log1p weight=matched15 prune=drop_amen_flags area=None blend=0.2 |
| g1_i6 | 1 | 51.7148 | 162.0446 | 135.04 | 0.5232 | crossover/mutation of area_readd+weight_high2: extra=[] target=log1p weight=none prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g2_i5 | 2 | 51.7368 | 160.4269 | 132.41 | 0.5416 | crossover/mutation of g1_i5+g1_i2: extra=[] target=log1p weight=log prune=drop_amen_flags area=None blend=0.25 |
| g1_i4 | 1 | 51.7374 | 160.5104 | 134.53 | 0.5267 | crossover/mutation of target_sqrt+blend_unmatched: extra=[] target=log1p weight=none prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g4_i13 | 4 | 51.8108 | 149.8668 | 132.78 | 0.5390 | crossover/mutation of g3_i7+g2_i11: extra=[] target=log1p weight=high3 prune=drop_text_kw area=all blend=0 |
| g6_i12 | 6 | 51.8501 | 157.6644 | 139.59 | 0.4905 | crossover/mutation of g3_i10+g3_i2: extra=[] target=log_clip999 weight=unmatched2 prune=drop_sparse area=None blend=0.0 |
| g7_i7 | 7 | 51.8629 | 152.6599 | 131.26 | 0.5495 | crossover/mutation of g6_i3+g6_i6: extra=['coord'] target=log1p weight=high2 prune=drop_text_kw area=None blend=0 |
| g3_i7 | 3 | 51.8644 | 148.7171 | 133.98 | 0.5306 | crossover/mutation of g1_i5+area_readd: extra=[] target=log1p weight=high3 prune=None area=all blend=0 |
| g4_i14 | 4 | 51.9123 | 158.9188 | 135.31 | 0.5213 | crossover/mutation of g3_i5+g1_i1: extra=[] target=log1p weight=log prune=drop_amen_flags area=['restaurants', 'employment', 'landmark'] blend=0 |
| target_clip999 | 0 | 51.9574 | 158.2862 | 139.64 | 0.4901 | log1p target clipped at 999 |
| g5_i14 | 5 | 51.9781 | 147.0620 | 133.22 | 0.5359 | crossover/mutation of g2_i11+g3_i7: extra=[] target=log1p weight=high3 prune=None area=all blend=0 |
| g9_i5 | 9 | 51.9980 | 159.6734 | 135.95 | 0.5167 | crossover/mutation of g8_i9+g8_i9: extra=[] target=log1p weight=log prune=drop_text_kw area=all blend=0.2 |
| g9_i0 | 9 | 52.0276 | 157.2180 | 139.56 | 0.4907 | crossover/mutation of g7_i6+g5_i7: extra=['coord'] target=log1p weight=clip_tail prune=drop_sparse area=all blend=0 |
| g5_i3 | 5 | 52.0440 | 159.5227 | 140.12 | 0.4866 | crossover/mutation of g3_i4+g2_i11: extra=['review_mine'] target=log_clip999 weight=log prune=None area=all blend=0.3 |
| g9_i15 | 9 | 52.0477 | 160.6253 | 138.99 | 0.4948 | crossover/mutation of g4_i11+g8_i12: extra=[] target=log1p weight=clip_tail prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g7_i5 | 7 | 52.0480 | 150.5361 | 132.06 | 0.5440 | crossover/mutation of g5_i11+g6_i10: extra=['review_mine'] target=log1p weight=high2 prune=drop_text_kw area=['restaurants', 'employment', 'landmark'] blend=0.3 |
| g4_i7 | 4 | 52.0681 | 143.2642 | 130.38 | 0.5555 | crossover/mutation of coord_kmeans+coord_kmeans: extra=['coord'] target=log1p weight=high3 prune=None area=None blend=0.0 |
| g5_i15 | 5 | 52.1446 | 151.6272 | 134.07 | 0.5300 | crossover/mutation of g3_i7+g3_i7: extra=['physical_ratios'] target=log1p weight=high3 prune=drop_sparse area=all blend=0 |
| g3_i9 | 3 | 52.1739 | 162.3395 | 141.85 | 0.4739 | crossover/mutation of baseline_retained+g1_i2: extra=[] target=log_clip999 weight=none prune=None area=all blend=0 |
| g4_i1 | 4 | 52.1993 | 159.0155 | 140.32 | 0.4851 | crossover/mutation of g2_i2+g3_i1: extra=[] target=log_clip999 weight=log prune=drop_text_kw area=None blend=0 |
| g2_i13 | 2 | 52.2860 | 160.0458 | 140.82 | 0.4815 | crossover/mutation of weight_high2+area_readd: extra=[] target=log1p weight=clip_tail prune=None area=all blend=0 |
| g9_i8 | 9 | 52.2940 | 146.9877 | 132.97 | 0.5377 | crossover/mutation of g5_i7+g7_i6: extra=['amenity_scores', 'coord'] target=log1p weight=high3 prune=drop_text_kw area=all blend=0 |
| g6_i14 | 6 | 52.3852 | 160.2141 | 141.23 | 0.4784 | crossover/mutation of g5_i11+area_readd: extra=['review_mine'] target=log_clip999 weight=none prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g5_i13 | 5 | 52.4036 | 147.3066 | 130.62 | 0.5538 | crossover/mutation of g4_i7+g4_i3: extra=['review_mine'] target=log1p weight=high3 prune=None area=None blend=0 |
| g7_i12 | 7 | 52.4423 | 153.8615 | 140.69 | 0.4824 | crossover/mutation of g5_i7+g1_i1: extra=[] target=log_clip999 weight=high2 prune=drop_text_kw area=None blend=0 |
| g7_i14 | 7 | 52.6045 | 144.6100 | 129.14 | 0.5639 | crossover/mutation of g3_i14+g6_i3: extra=[] target=log1p weight=high2 prune=None area=None blend=0 |
| g2_i3 | 2 | 52.7844 | 161.3526 | 137.33 | 0.5069 | crossover/mutation of g1_i13+g1_i10: extra=['review_mine'] target=log_clip2000 weight=log prune=drop_amen_flags area=None blend=0 |
| g1_i12 | 1 | 53.2835 | 156.4273 | 132.19 | 0.5431 | crossover/mutation of target_sqrt+blend_unmatched: extra=[] target=sqrt weight=none prune=None area=None blend=0.25 |
| g10_i7 | 10 | 53.4334 | 147.3796 | 139.13 | 0.4938 | crossover/mutation of g4_i11+g6_i4: extra=[] target=raw_clip999 weight=clip_tail prune=None area=None blend=0.3 |
| g4_i9 | 4 | 53.5516 | 157.7574 | 135.53 | 0.5197 | crossover/mutation of area_readd+g3_i2: extra=[] target=sqrt weight=none prune=drop_sparse area=None blend=0.2 |
| g8_i7 | 8 | 53.6624 | 147.3491 | 138.48 | 0.4985 | crossover/mutation of g3_i4+g4_i11: extra=['missing_pattern', 'review_mine'] target=raw_clip999 weight=clip_tail prune=None area=all blend=0.4 |
| g1_i3 | 1 | 53.7538 | 153.2006 | 131.98 | 0.5445 | crossover/mutation of baseline_retained+target_sqrt: extra=[] target=sqrt weight=none prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g8_i2 | 8 | 53.8235 | 148.3475 | 136.76 | 0.5110 | crossover/mutation of g7_i9+g7_i8: extra=['coord'] target=raw_clip999 weight=log prune=None area=None blend=0.3 |
| target_sqrt | 0 | 53.8370 | 153.3012 | 131.91 | 0.5450 | sqrt target |
| g9_i1 | 9 | 54.1113 | 145.2064 | 132.89 | 0.5383 | crossover/mutation of g7_i6+g7_i0: extra=['review_mine'] target=sqrt weight=high2 prune=drop_sparse area=all blend=0 |
| g9_i14 | 9 | 54.1701 | 148.4469 | 137.60 | 0.5049 | crossover/mutation of g5_i7+g6_i1: extra=['coord'] target=raw_clip999 weight=none prune=drop_text_kw area=None blend=0 |
| g9_i9 | 9 | 54.2244 | 147.7018 | 136.11 | 0.5156 | crossover/mutation of g8_i12+g7_i0: extra=[] target=raw_clip999 weight=unmatched2 prune=None area=None blend=0.3 |
| g6_i11 | 6 | 54.2516 | 152.6232 | 132.48 | 0.5411 | crossover/mutation of g3_i5+g5_i12: extra=[] target=sqrt weight=log prune=drop_sparse area=['restaurants', 'employment', 'landmark'] blend=0 |
| g4_i0 | 4 | 54.3085 | 153.1284 | 132.55 | 0.5406 | crossover/mutation of g2_i11+g1_i1: extra=[] target=sqrt weight=log prune=None area=None blend=0 |
| g7_i3 | 7 | 54.3293 | 143.1785 | 139.76 | 0.4893 | crossover/mutation of g4_i11+g4_i11: extra=[] target=raw_clip999 weight=clip_tail prune=None area=None blend=0 |
| g4_i11 | 4 | 54.3646 | 142.1034 | 139.81 | 0.4889 | crossover/mutation of g3_i1+g2_i11: extra=[] target=raw_clip999 weight=clip_tail prune=None area=None blend=0 |
| g3_i11 | 3 | 54.4489 | 153.2097 | 131.43 | 0.5483 | crossover/mutation of g1_i11+g1_i2: extra=[] target=sqrt weight=log prune=None area=all blend=0 |
| g1_i11 | 1 | 54.5012 | 151.6835 | 132.25 | 0.5427 | crossover/mutation of weight_high2+baseline_retained: extra=[] target=sqrt weight=log prune=None area=None blend=0 |
| g7_i9 | 7 | 54.5329 | 141.8223 | 136.53 | 0.5126 | crossover/mutation of g5_i11+g6_i6: extra=['coord'] target=raw_clip999 weight=high2 prune=drop_sparse area=all blend=0.2 |
| g2_i12 | 2 | 54.7325 | 154.5063 | 129.31 | 0.5628 | crossover/mutation of g1_i11+g1_i5: extra=[] target=sqrt weight=log prune=None area=None blend=0 |
| g8_i15 | 8 | 54.7737 | 145.9723 | 139.91 | 0.4882 | crossover/mutation of g1_i13+g4_i11: extra=['coord'] target=raw_clip999 weight=clip_tail prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g5_i4 | 5 | 54.8350 | 151.3045 | 130.86 | 0.5522 | crossover/mutation of g2_i11+g3_i5: extra=[] target=sqrt weight=log prune=drop_text_kw area=None blend=0 |
| g7_i15 | 7 | 54.8742 | 143.8714 | 137.18 | 0.5080 | crossover/mutation of g5_i11+g1_i13: extra=['coord'] target=raw_clip999 weight=log prune=drop_sparse area=None blend=0 |
| g8_i10 | 8 | 55.0275 | 143.6950 | 131.29 | 0.5493 | crossover/mutation of g7_i6+g7_i13: extra=['coord'] target=sqrt weight=high3 prune=None area=None blend=0 |
| g10_i12 | 10 | 55.0967 | 138.9394 | 138.78 | 0.4964 | crossover/mutation of g4_i11+g6_i6: extra=['name_mine'] target=raw_clip999 weight=clip_tail prune=None area=None blend=0 |
| g9_i11 | 9 | 55.1159 | 144.0076 | 136.44 | 0.5132 | crossover/mutation of g1_i13+g7_i0: extra=[] target=raw_clip999 weight=log prune=None area=None blend=0.0 |
| g6_i5 | 6 | 55.1319 | 144.2102 | 139.98 | 0.4876 | crossover/mutation of g4_i11+g4_i3: extra=[] target=raw_clip999 weight=clip_tail prune=None area=None blend=0 |
| g3_i5 | 3 | 55.2154 | 140.8058 | 137.37 | 0.5066 | crossover/mutation of g2_i2+weight_log: extra=[] target=raw_clip999 weight=log prune=drop_text_kw area=['restaurants', 'employment', 'landmark'] blend=0 |
| g6_i2 | 6 | 55.2951 | 141.7100 | 136.99 | 0.5093 | crossover/mutation of g3_i5+g5_i14: extra=['review_mine'] target=raw_clip999 weight=log prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g10_i13 | 10 | 55.3139 | 140.7885 | 137.59 | 0.5050 | crossover/mutation of g7_i10+g7_i13: extra=['review_mine'] target=raw_clip999 weight=high3 prune=None area=None blend=0.2 |
| g2_i2 | 2 | 55.3835 | 142.2577 | 137.57 | 0.5051 | crossover/mutation of g1_i5+weight_log: extra=[] target=raw_clip999 weight=log prune=None area=None blend=0 |
| g3_i1 | 3 | 55.3835 | 142.2577 | 137.57 | 0.5051 | crossover/mutation of g1_i11+g2_i2: extra=[] target=raw_clip999 weight=log prune=None area=None blend=0 |
| g5_i6 | 5 | 55.3895 | 142.6656 | 137.65 | 0.5046 | crossover/mutation of g3_i1+g4_i13: extra=[] target=raw_clip999 weight=log prune=None area=all blend=0 |
| g9_i10 | 9 | 55.4170 | 140.3353 | 137.74 | 0.5039 | crossover/mutation of g6_i6+g7_i0: extra=[] target=raw_clip999 weight=high3 prune=drop_sparse area=None blend=0.2 |
| g7_i11 | 7 | 55.4365 | 145.3987 | 137.22 | 0.5076 | crossover/mutation of g3_i5+g6_i1: extra=[] target=raw_clip999 weight=none prune=drop_text_kw area=['restaurants', 'employment', 'landmark'] blend=0.0 |
| g6_i15 | 6 | 55.5191 | 142.0008 | 137.51 | 0.5055 | crossover/mutation of g5_i14+g3_i10: extra=[] target=raw_clip999 weight=high3 prune=None area=None blend=0.3 |
| g10_i14 | 10 | 55.6214 | 141.0667 | 138.94 | 0.4952 | crossover/mutation of g4_i11+g7_i13: extra=[] target=raw_clip999 weight=clip_tail prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g10_i9 | 10 | 55.6692 | 140.4416 | 132.55 | 0.5406 | crossover/mutation of g9_i4+g6_i4: extra=[] target=sqrt weight=high3 prune=drop_amen_flags area=['restaurants', 'employment', 'landmark'] blend=0.0 |
| g8_i0 | 8 | 55.7309 | 137.4564 | 137.76 | 0.5038 | crossover/mutation of g3_i4+g3_i5: extra=[] target=raw_clip999 weight=high2 prune=None area=all blend=0 |
| g10_i2 | 10 | 55.9247 | 137.3856 | 138.25 | 0.5002 | crossover/mutation of g8_i0+g9_i4: extra=[] target=raw_clip999 weight=high2 prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g3_i4 | 3 | 56.0072 | 138.4929 | 137.66 | 0.5045 | crossover/mutation of g1_i10+g1_i1: extra=['review_mine'] target=raw_clip999 weight=high2 prune=None area=all blend=0 |
| g8_i14 | 8 | 56.0137 | 137.6329 | 136.94 | 0.5096 | crossover/mutation of g7_i13+g5_i7: extra=[] target=raw_clip999 weight=high3 prune=None area=['restaurants', 'employment', 'landmark'] blend=0.2 |
| g10_i5 | 10 | 56.0366 | 134.7271 | 137.34 | 0.5068 | crossover/mutation of g5_i7+g6_i1: extra=['coord'] target=raw_clip999 weight=high3 prune=None area=None blend=0 |
| g6_i3 | 6 | 56.1836 | 139.7486 | 137.40 | 0.5063 | crossover/mutation of g3_i5+g1_i1: extra=[] target=raw_clip999 weight=high2 prune=drop_text_kw area=['restaurants', 'employment', 'landmark'] blend=0 |
| g9_i12 | 9 | 56.1892 | 139.2309 | 136.92 | 0.5098 | crossover/mutation of g7_i13+g3_i5: extra=['review_mine'] target=raw_clip999 weight=log prune=None area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g5_i11 | 5 | 56.3269 | 139.1165 | 137.59 | 0.5050 | crossover/mutation of g3_i4+g3_i5: extra=['review_mine'] target=raw_clip999 weight=high2 prune=drop_text_kw area=['restaurants', 'employment', 'landmark'] blend=0 |
| g7_i1 | 7 | 56.3489 | 139.5607 | 137.96 | 0.5023 | crossover/mutation of g6_i3+g6_i6: extra=[] target=raw_clip999 weight=high2 prune=drop_text_kw area=None blend=0 |
| g5_i7 | 5 | 56.3671 | 133.5239 | 138.03 | 0.5018 | crossover/mutation of g4_i13+g3_i5: extra=[] target=raw_clip999 weight=high3 prune=drop_text_kw area=all blend=0 |
| g7_i0 | 7 | 56.5793 | 137.2510 | 138.35 | 0.4995 | crossover/mutation of g6_i8+g5_i7: extra=[] target=raw_clip999 weight=high3 prune=None area=all blend=0.0 |
| g10_i6 | 10 | 56.8742 | 136.3803 | 138.50 | 0.4984 | crossover/mutation of g9_i4+g8_i9: extra=['coord', 'physical_ratios'] target=raw_clip999 weight=high3 prune=drop_amen_flags area=all blend=0 |
| g7_i13 | 7 | 56.8817 | 135.8579 | 138.04 | 0.5017 | crossover/mutation of g3_i4+g6_i8: extra=['review_mine'] target=raw_clip999 weight=high3 prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g8_i13 | 8 | 57.0901 | 137.6001 | 137.32 | 0.5069 | crossover/mutation of g7_i6+g4_i11: extra=['amenity_scores'] target=raw_clip999 weight=high2 prune=drop_sparse area=None blend=0 |
| g9_i4 | 9 | 57.2973 | 135.5788 | 138.74 | 0.4967 | crossover/mutation of g3_i5+g6_i6: extra=[] target=raw_clip999 weight=high3 prune=drop_amen_flags area=['restaurants', 'employment', 'landmark'] blend=0 |
| g10_i8 | 10 | 57.7397 | 134.5301 | 137.18 | 0.5079 | crossover/mutation of g7_i13+g1_i13: extra=['review_mine'] target=raw_clip999 weight=high3 prune=None area=['restaurants', 'employment', 'landmark'] blend=0 |
| g10_i15 | 10 | 58.1460 | 132.5801 | 138.30 | 0.4999 | crossover/mutation of g3_i5+g9_i4: extra=[] target=raw_clip999 weight=high3 prune=drop_amen_flags area=['restaurants', 'employment', 'landmark'] blend=0 |
| g9_i6 | 9 | 75.2755 | 262.1843 | 175.11 | 0.1982 | crossover/mutation of g7_i13+g6_i1: extra=['micro_price', 'review_mine'] target=raw_clip999 weight=high3 prune=None area=None blend=0 |
| g10_i3 | 10 | 76.0069 | 258.5065 | 175.56 | 0.1941 | crossover/mutation of g9_i4+g6_i6: extra=['micro_price'] target=raw_clip999 weight=high3 prune=drop_sparse area=['acs_', 'subway', 'cbd', 'zori'] blend=0 |
| g2_i1 | 2 | 76.8470 | 272.6073 | 179.31 | 0.1593 | crossover/mutation of area_readd+coord_kmeans: extra=['micro_price'] target=log1p weight=none prune=None area=all blend=0 |
| all_mine | 0 | 76.8661 | 272.0985 | 179.54 | 0.1571 | name+coord+micro+review+stay+host mining |
| micro_price | 0 | 77.5033 | 273.8526 | 180.07 | 0.1521 | micro-location LOO price surface (neigh/grid/boro-room) |

## 內圈

對外圈最佳整體個體 g8_i12 跑 validation 目標 TPE，有效 trial 62 次，種子 t22 + pooled median，loss 固定 RMSE。

## Top 5 OOF 複核

| trial | valid 整體 | valid 高價 | OOF 整體 | OOF 高價 | OOF RMSE | OOF R2 |
|---|---|---|---|---|---|---|
| 38 | 50.5683 | 154.8572 | 64.6354 | 165.6569 | 866.38 | 0.0277 |
| 0 | 50.7303 | 152.7834 | 64.9763 | 166.6711 | 866.57 | 0.0273 |
| 21 | 51.3783 | 154.6371 | 64.9065 | 165.8504 | 866.26 | 0.0280 |
| 17 | 50.7885 | 158.0209 | 64.6193 | 165.0626 | 866.61 | 0.0272 |
| 22 | 50.8291 | 157.4448 | 64.7053 | 164.8129 | 866.64 | 0.0271 |

## 最終版

OOF 定案 trial 17，參數 `{"iterations": 2600, "depth": 9, "learning_rate": 0.023383295954196817, "l2_leaf_reg": 1.9244607704020797, "random_strength": 1.7207478798091036, "bootstrap_type": "Bernoulli", "grow_policy": "Depthwise", "subsample": 0.88715788276568, "boosting_type": "Plain"}`。

- OOF：整體 64.6193、高價 165.0626、RMSE 866.61、R2 0.0272
- Validation 確認：整體 50.7885、高價 158.0209、RMSE 131.78、R2 0.5459（基準 retained_combo 51.1315/157.3923）

## 效度提醒

外圈與內圈皆以 validation 挑選，adaptive overfitting 明講：validation 數字偏樂觀，定案以 OOF 為主證據；test 於定案後經使用者授權評估 top 5（定案 trial 17 test 52.0192／157.4091／130.59／0.5548），未用於挑模型，詳見 STAGE_REPORT_2026-12-15.md 第 7.5 節。Detailed 欄位 vintage 混雜（2026 優先、2019 補缺）與存續偏誤提醒不變。微地點價格面為 train 內 LOO 編碼，不用同一房源歷史價格。

## 復現

```
cd ~/workspace/airbnb-autoresearch-copy && ~/workspace/airbnb-autoresearch-venv/bin/python ~/workspace/airbnb-autoresearch-prepared/external_features/scripts/ga_high_autonomy.py
```
