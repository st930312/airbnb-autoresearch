# Drive 備份清單 2026-12-15（Trial17 交接）

上傳至 Drive「Airbnb AutoResearch」資料夾，不使用 ZIP；同名檔案以更新方式處理避免重複。
OOF 逐 fold 預測合併為每 trial 一檔（idx/pred/fold，14,531 列全覆蓋），原始逐 fold 檔保留本地 `external_features/ga/oof/`。

| Drive 檔名 | bytes | SHA-256 | 本地來源 |
|---|---:|---|---|
| validation_routing_preds.npz | 340571 | `f7e10cc09884f763e743e2650974cac59ff51f0b6b1afdf97fc6158c67861248` | external_features/detailed_oof/validation_routing_preds.npz（ga Data() 重訓必需；以 inference/restore_backup_artifacts.py 還原放置） |
| base_oof_pred.npz | 349484 | `1dfa79a40764714d2e6433e3e5c2c64d7a67d1707143dd151112e51e389762c0` | external_features/oof/base_fold0-4.npz 合併 |
| detailed_features_test.csv | 1794077 | `78c7ecbcbc6dc732419d16dfe91d99cd2f0ece1abc061fda784498fc5509e8cf` | external_features/detailed_features_test.csv |
| detailed_features_train.csv | 8271983 | `944117c12ff5daa36b9c186b859cf1bd36aecb9d39ff8098771e14ab6c4045ca` | external_features/detailed_features_train.csv |
| detailed_features_valid.csv | 1763739 | `20cafce375b53423c4619da25718f8254a42e028ac1bcdbd7651bbe754c07021` | external_features/detailed_features_valid.csv |
| external_columns.json | 1086 | `5a13f336c4843acd08bbd5d1d0ff0b921da5aea1d2fbe98a7c05f466b8ac6ce0` | external_features/columns.json |
| external_features_test.csv | 682399 | `1d3bb912096ca6e9a0b656cda4ac6ef237653bf87e536a1cf3d092db9a161e80` | external_features/external_features_test.csv |
| external_features_train.csv | 3185220 | `dbe883aea9010b452bfdc74b8a35e618a4bbccf6b0b9f96a0af085a177eb416e` | external_features/external_features_train.csv |
| external_features_valid.csv | 682779 | `1d62b56ffe969c6e947d009342e11a2bc576f56af038186d4fbbb1f532ff56dd` | external_features/external_features_valid.csv |
| fold_manifest.json | 2704 | `fad174a3e252fb36f14557016b8415354ddcdbf74ac3c7f0530f54d30d3a9ec3` | external_features/oof/fold_manifest.json |
| ga_inner_study.sqlite | 274432 | `dec27457ac690352c0376d4b1fa487b3937604f0fd0da4effea6f2bda11b527d` | external_features/ga/inner/study.sqlite |
| ga_inner_trial17.json | 962 | `832e3c5d8a4ace178af5dbd9bc38b87350bd6aeedcca7874a7e5a32bd932b600` | external_features/ga/inner/trial17.json |
| ga_oof_trial0_pred.npz | 349484 | `6d40399bb1b9ddf3718c4e14bfc5cc5c4a7839911d9972764e601a723417f5c8` | external_features/ga/oof/trial0_fold0-4.npz 合併 |
| ga_oof_trial17_pred.npz | 349484 | `ab0c6576c7380662ac3258437d15c3fc5de4910c2ef9ce836cffb1326b3f2b01` | external_features/ga/oof/trial17_fold0-4.npz 合併 |
| ga_oof_trial21_pred.npz | 349484 | `f6e65ecd63a56dd0cee0bf1273042ba1d50ca40731e04b9afe730dc4186d7bde` | external_features/ga/oof/trial21_fold0-4.npz 合併 |
| ga_oof_trial22_pred.npz | 349484 | `a8d39e765bfaa82bb6a19e0c25f1e8a571406fdd0da917f3fe8515db81121081` | external_features/ga/oof/trial22_fold0-4.npz 合併 |
| ga_oof_trial38_pred.npz | 349484 | `a5be7082616d9692c049d08b903710681264c30f5e535bea81a2f96b4338c8ce` | external_features/ga/oof/trial38_fold0-4.npz 合併 |
| ga_state.json | 254091 | `ef32dcd67dc26a261a96d04c7cab018afbc20c44af0959f0e82d745e4b9270e6` | external_features/ga/state.json |
| trial17_MODEL_CARD.md | 4550 | `7785538a03ee2408a464423eb246b026121993bd5c47a845433ce83602db15fa` | final_model_trial17/MODEL_CARD.md |
| trial17_base_model.cbm | 13914768 | `a358ddcac9d61662b4f590e53ff745e0a482c27f1087734b9e829629b9147050` | final_model_trial17/model/base_model.cbm |
| trial17_example_input.csv | 4295 | `258de81d777919111081b393c116bb62c28ef5e780348f5c5509bb75c3f21847` | final_model_trial17/example_input.csv |
| trial17_final_valid_pred.npz | 25150 | `e7852efff0504ac20e71ab0d448acf73ee4b9ccb725b795a347d407df36db7fd` | external_features/ga/final_valid_pred.npz |
| trial17_main_model.cbm | 34402736 | `cb70a754eb512f88c5a3b0402c3d1e1708390547f4fb0b62c76d6d5137ffaeeb` | final_model_trial17/model/main_model.cbm |
| trial17_metadata.json | 136895 | `09916222caf63030561368108884696aedddf6951c73d7ca894fd71d3b3e5afb` | final_model_trial17/model/metadata.json |
| trial17_predict.py | 15238 | `55c4c13222b5f94d33d48470d6e9d10ae14c1c6a3e5ff1a0e5234292de32c7d9` | final_model_trial17/predict.py |
| trial17_preprocessing_state.npz | 304302 | `b8d01a6925a6c1a70dbb5340ef55392cb4cffc889a08d4e94da3fbc9252873c8` | final_model_trial17/model/preprocessing_state.npz |
| trial17_refit_validation_pred.npz | 290303 | `f7e7040727888c9cbb634ffe94cd074a62798bd273f77d4a3e97c669b0d26da6` | final_model_trial17/refit_validation_pred.npz |
| trial17_test_pred.npz | 290303 | `ecabb5555030045fc2ab9cd804be42387761815da9599f5ce4354104207f9f2d` | external_features/ga/test_stage_2026-12-15_final/inner_trial17.npz |
| trial17_train_final_model.py | 14328 | `9c477fef729451e7c5b46e4b7864d94b681a0d50ed0c045e3be87e9a1fba7194` | final_model_trial17/train_final_model.py |
| trial17_validation_verification.json | 1089 | `3d8df0bedca451196c310bc74e4e98203af2a0fba8ce0949cdb8204d8c7f4181` | final_model_trial17/validation_verification.json |
| trial17_verify_portable.py | 3216 | `7b9f072616a68f17f514ec60e5250114a86346a8476b18a403d702711d02dad0` | final_model_trial17/verify_portable.py |

## 已在 Drive、未重複上傳

- ga_results.json、test_stage_2026-12-15_results.json、GA_HIGH_AUTONOMY_REPORT.md、STAGE_REPORT_2026-12-15.md（2026-12-15 已上傳）
- external-data/ 子資料夾：十族外部原始資料與 detailed union/原始 listings（2026-12-13 已上傳）
- detailed_oof_results.json / detailed_routing_validation_results.json / external_oof_results.json 等報告與結果 json（先前已上傳）

## 未備份（保留本地）

- GA 全部個體逐筆預測（ga/indiv/*.npz，176 個）與 inner 全部 trial 逐筆預測：可由 ga_results.json + study 重現，體積與檔案數大，未逐檔上傳
- ga/cache.pkl（74MB 衍生快取，可由原始資料重建）
- Optuna-100 全部 trial model.cbm（先前已有 pareto_models zip 與 studies zip 在 Drive，本次不重複）
