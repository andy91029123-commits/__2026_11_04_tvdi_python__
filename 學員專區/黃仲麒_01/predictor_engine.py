import os
import sys
import joblib
import pandas as pd

def split_skills(text):
    if not text:
        return []
    return [t.strip() for t in str(text).split(',') if t.strip()]

class JobFamilyPredictor:
    def __init__(self, pkl_path):
        # 確保反序列化時無論當初從 __main__ 或其他模組儲存皆可找到 split_skills
        main_mod = sys.modules.get('__main__')
        if main_mod is not None and not hasattr(main_mod, 'split_skills'):
            setattr(main_mod, 'split_skills', split_skills)

        bundle = joblib.load(pkl_path)
        self.pipeline = bundle['pipeline']
        self.model_name = bundle['model_name']
        self.C = bundle['C']
        self.min_df = bundle['min_df']
        self.active_45_cols = bundle['active_45_cols']
        self.dropped_zero_cols = bundle.get('dropped_zero_cols', [])
        self.classes = bundle['classes']

    def predict(self, selected_certs_stds, selected_skills):
        row = {'job_skills_pure': ', '.join(selected_skills)}
        selected_set = set(selected_certs_stds)
        for col in self.active_45_cols:
            row[col] = 1 if col in selected_set else 0

        df_in = pd.DataFrame([row])[['job_skills_pure'] + self.active_45_cols]
        probas = self.pipeline.predict_proba(df_in)[0]
        pred_label = self.classes[int(probas.argmax())]

        ranked = sorted(
            [{'job_family': cls, 'probability': float(p)} for cls, p in zip(self.classes, probas)],
            key=lambda x: x['probability'],
            reverse=True
        )
        return {
            'top_job_family': pred_label,
            'rankings': ranked
        }