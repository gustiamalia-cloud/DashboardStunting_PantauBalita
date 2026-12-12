"""Modul pemodelan Machine Learning (K-Means, Decision Tree, Naive Bayes) untuk PantauBalita."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
    silhouette_score,
)
from sklearn.naive_bayes import GaussianNB
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from src.data_loader import CATEGORY_ORDER, INDICATOR_SHORT, MODEL_FEATURES


@st.cache_resource(show_spinner="Menjalankan evaluasi K-Means (k = 2..6)...")
def run_kmeans_sweep(df: pd.DataFrame) -> Dict[str, Any]:
    """Menjalankan StandardScaler + K-Means untuk k=2..6 dan PCA 2D pada seluruh dataset."""
    X = df[MODEL_FEATURES].to_numpy()
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    pca = PCA(n_components=2, random_state=42)
    X_pca = pca.fit_transform(X_scaled)
    explained_var = pca.explained_variance_ratio_ * 100.0

    sweep_rows = []
    models: Dict[int, Dict[str, Any]] = {}
    for k in range(2, 7):
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X_scaled)
        sil = float(silhouette_score(X_scaled, labels))
        inertia = float(km.inertia_)
        sweep_rows.append({"k": k, "inertia": inertia, "silhouette": sil})
        models[k] = {
            "model": km,
            "labels": labels,
            "silhouette": sil,
            "inertia": inertia,
        }

    sweep_df = pd.DataFrame(sweep_rows)
    best_k = int(sweep_df.loc[sweep_df["silhouette"].idxmax(), "k"])

    return {
        "scaler": scaler,
        "X_scaled": X_scaled,
        "X_pca": X_pca,
        "pca_explained_var": explained_var,
        "sweep_df": sweep_df,
        "models": models,
        "best_k": best_k,
    }


def build_cluster_profile(df: pd.DataFrame, cluster_labels: np.ndarray) -> pd.DataFrame:
    """Menghitung profil tiap cluster; rata-rata stunting hanya untuk interpretasi."""
    temp = df.copy()
    temp["cluster"] = cluster_labels
    # Urutkan nomor label cluster berdasarkan rata-rata underweight agar konsisten
    order = (
        temp.groupby("cluster")["underweight"]
        .mean()
        .sort_values(ascending=True)
        .index.tolist()
    )
    remap = {old: idx for idx, old in enumerate(order)}
    temp["cluster_ordered"] = temp["cluster"].map(remap)

    profile = (
        temp.groupby("cluster_ordered", as_index=False)
        .agg(
            jumlah_baris=("id_wilayah", "count"),
            jumlah_wilayah_unik=("id_wilayah", "nunique"),
            underweight_pct=("underweight_pct", "mean"),
            wasting_pct=("wasting_pct", "mean"),
            severe_wasting_pct=("severe_wasting_pct", "mean"),
            overweight_pct=("overweight_pct", "mean"),
            stunting_pct_interpretasi=("stunting_pct", "mean"),
            kategori_dominan=("label_stunting", lambda s: s.value_counts().index[0]),
        )
        .sort_values("cluster_ordered")
    )
    profile["nama_cluster"] = profile["cluster_ordered"].apply(lambda c: f"Cluster {c + 1}")
    return profile, temp["cluster_ordered"].to_numpy()


def _compute_clf_metrics(y_true: pd.Series, y_pred: np.ndarray) -> Dict[str, Any]:
    """Menghitung akurasi, macro metrics, metrik per kelas, dan confusion matrix."""
    acc = float(accuracy_score(y_true, y_pred))
    prec, rec, f1, sup = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=CATEGORY_ORDER,
        zero_division=0,
    )
    per_class_df = pd.DataFrame(
        {
            "Kategori": CATEGORY_ORDER,
            "Presisi": prec,
            "Recall": rec,
            "F1-Score": f1,
            "Jumlah Uji (Support)": sup.astype(int),
        }
    )
    macro_prec = float(np.mean(prec))
    macro_rec = float(np.mean(rec))
    macro_f1 = float(np.mean(f1))
    cm = confusion_matrix(y_true, y_pred, labels=CATEGORY_ORDER)
    return {
        "accuracy": acc,
        "macro_precision": macro_prec,
        "macro_recall": macro_rec,
        "macro_f1": macro_f1,
        "per_class": per_class_df,
        "confusion_matrix": cm,
    }


@st.cache_resource(show_spinner="Melatih dan menguji model klasifikasi...")
def run_classification_models(df: pd.DataFrame) -> Dict[str, Any]:
    """Melatih Decision Tree dan Gaussian Naive Bayes dengan split berbasis tahun."""
    train_df = df[df["tahun"] <= 2022].copy()
    test_df = df[df["tahun"] >= 2023].copy()

    X_train = train_df[MODEL_FEATURES]
    y_train = train_df["label_stunting"].astype(str)
    X_test = test_df[MODEL_FEATURES]
    y_test = test_df["label_stunting"].astype(str)

    dt_model = DecisionTreeClassifier(max_depth=5, random_state=42)
    dt_model.fit(X_train, y_train)
    dt_pred = dt_model.predict(X_test)
    dt_metrics = _compute_clf_metrics(y_test, dt_pred)

    nb_model = GaussianNB()
    nb_model.fit(X_train, y_train)
    nb_pred = nb_model.predict(X_test)
    nb_metrics = _compute_clf_metrics(y_test, nb_pred)

    feat_imp_df = (
        pd.DataFrame(
            {
                "Fitur": [INDICATOR_SHORT[f] for f in MODEL_FEATURES],
                "Nama Kolom": MODEL_FEATURES,
                "Importance": dt_model.feature_importances_,
            }
        )
        .sort_values("Importance", ascending=False)
        .reset_index(drop=True)
    )

    return {
        "n_train": int(len(train_df)),
        "n_test": int(len(test_df)),
        "dt_model": dt_model,
        "nb_model": nb_model,
        "dt_metrics": dt_metrics,
        "nb_metrics": nb_metrics,
        "feature_importance": feat_imp_df,
        "train_label_dist": train_df["label_stunting"].value_counts().reindex(CATEGORY_ORDER, fill_value=0).to_dict(),
        "test_label_dist": test_df["label_stunting"].value_counts().reindex(CATEGORY_ORDER, fill_value=0).to_dict(),
    }


def run_custom_kmeans_sweep(df_sub: pd.DataFrame, features: list[str]) -> Dict[str, Any]:
    """Menjalankan evaluasi K-Means (k=2..6) untuk subset tahun/wilayah dan fitur indikator terpilih."""
    X = df_sub[features].to_numpy()
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    sweep_rows = []
    for k in range(2, 7):
        if len(df_sub) <= k:
            continue
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X_scaled)
        sil = float(silhouette_score(X_scaled, labels)) if len(set(labels)) > 1 else 0.0
        sweep_rows.append({"k": k, "inertia": float(km.inertia_), "silhouette": sil})

    sweep_df = pd.DataFrame(sweep_rows)
    best_k = int(sweep_df.loc[sweep_df["silhouette"].idxmax(), "k"]) if not sweep_df.empty else 2
    return {"sweep_df": sweep_df, "best_k": best_k}


def evaluate_classification_subset(
    df_all: pd.DataFrame,
    eval_years: list[int],
    eval_provs: list[str],
    features: list[str],
) -> Dict[str, Any]:
    """Melatih Decision Tree & Naive Bayes pada fitur terpilih lalu mengevaluasi pada tahun & wilayah terpilih."""
    train_df = df_all[(df_all["tahun"] <= 2022) & (df_all["provinsi"].isin(eval_provs))].copy()
    if train_df.empty or train_df["label_stunting"].nunique() < 2:
        train_df = df_all[df_all["tahun"] <= 2022].copy()

    eval_df = df_all[(df_all["tahun"].isin(eval_years)) & (df_all["provinsi"].isin(eval_provs))].copy()
    if eval_df.empty:
        return {"empty": True}

    X_train = train_df[features]
    y_train = train_df["label_stunting"].astype(str)
    X_eval = eval_df[features]
    y_eval = eval_df["label_stunting"].astype(str)

    dt_model = DecisionTreeClassifier(max_depth=5, random_state=42)
    dt_model.fit(X_train, y_train)
    dt_metrics = _compute_clf_metrics(y_eval, dt_model.predict(X_eval))

    nb_model = GaussianNB()
    nb_model.fit(X_train, y_train)
    nb_metrics = _compute_clf_metrics(y_eval, nb_model.predict(X_eval))

    feat_imp_df = (
        pd.DataFrame(
            {
                "Fitur": [INDICATOR_SHORT[f] for f in features],
                "Nama Kolom": features,
                "Importance": dt_model.feature_importances_,
            }
        )
        .sort_values("Importance", ascending=False)
        .reset_index(drop=True)
    )

    return {
        "empty": False,
        "n_eval": int(len(eval_df)),
        "dt_metrics": dt_metrics,
        "nb_metrics": nb_metrics,
        "feature_importance": feat_imp_df,
    }

