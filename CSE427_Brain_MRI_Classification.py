"""Compare three feature pipelines for four-class brain MRI classification.

Run with Python from a writable project folder. Dependencies are NumPy, pandas, Pillow,
Matplotlib, scikit-learn, scikit-image, threadpoolctl, PyTorch, and torchvision.
The dataset ZIP and pretrained weights download on first use. The evaluation tables
and figures are written to audit_outputs.
"""


def main():
    from collections import defaultdict
    from hashlib import sha256
    from io import BytesIO
    from pathlib import Path, PurePosixPath
    from platform import processor
    from urllib.request import Request, urlopen
    from zipfile import ZipFile, is_zipfile
    import json
    import re
    import shutil
    import sys

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        import pandas as pd
        import torch
        import torchvision
        from PIL import Image
        from sklearn.model_selection import StratifiedGroupKFold
    except ModuleNotFoundError as error:
        raise RuntimeError(
            f"Missing module {error.name!r}. "
            "Install it in the Python environment used to run this script."
        ) from error

    DATASET = "mohammadhossein77/brain-tumors-dataset"
    ARCHIVE_PATH = Path("crystal_clean.zip").expanduser().resolve()
    OUTPUT_DIR = Path("audit_outputs")
    OUTPUT_DIR.mkdir(exist_ok=True)
    WEIGHTS_DIR = Path(".torch_cache") / "hub" / "checkpoints"
    RANDOM_SEED = 427
    USE_CUDA = True

    print(f"Python: {sys.version.split()[0]} | PyTorch: {torch.__version__} | Torchvision: {torchvision.__version__}")
    device = torch.device("cpu")
    if USE_CUDA and torch.cuda.is_available():
        cuda_device = torch.device("cuda:0")
        try:
            torch.empty(1, device=cuda_device).fill_(1)
            torch.cuda.synchronize(cuda_device)
        except RuntimeError as error:
            print(f"CUDA startup check failed. Using CPU. {error}")
        else:
            device = cuda_device
    elif USE_CUDA:
        print(f"CUDA is unavailable (PyTorch CUDA build: {torch.version.cuda}). Using CPU.")

    if device.type == "cuda":
        DEVICE_NAME = torch.cuda.get_device_name(device)
        print(f"ResNet50 feature device: {device} ({DEVICE_NAME}, CUDA {torch.version.cuda})")
    else:
        DEVICE_NAME = processor() or "CPU"
        print(f"ResNet50 feature device: {device} ({DEVICE_NAME})")

    def display(frame):
        print(frame.to_string())


    if not ARCHIVE_PATH.exists():
        request = Request(
            f"https://www.kaggle.com/api/v1/datasets/download/{DATASET}",
            headers={"Accept": "application/zip"},
        )
        temporary_path = ARCHIVE_PATH.with_suffix(".zip.part")
        try:
            ARCHIVE_PATH.parent.mkdir(parents=True, exist_ok=True)
            print(f"Downloading the dataset to {ARCHIVE_PATH} ...")
            with urlopen(request, timeout=60) as response, temporary_path.open("wb") as destination:
                shutil.copyfileobj(response, destination, length=1024 * 1024)
            if not is_zipfile(temporary_path):
                raise ValueError("The download is not a ZIP archive.")
            temporary_path.replace(ARCHIVE_PATH)
        except (OSError, ValueError) as error:
            temporary_path.unlink(missing_ok=True)
            raise RuntimeError(
                f"Could not download the dataset from Kaggle: {error}. "
                f"Save the published ZIP at {ARCHIVE_PATH}, or update ARCHIVE_PATH and rerun."
            ) from error

    if not is_zipfile(ARCHIVE_PATH):
        raise ValueError(f"Invalid ZIP archive: {ARCHIVE_PATH}")

    with ARCHIVE_PATH.open("rb") as dataset_file:
        archive_sha256 = sha256()
        for block in iter(lambda: dataset_file.read(1024 * 1024), b""):
            archive_sha256.update(block)
        archive_sha256 = archive_sha256.hexdigest()

    print(f"Dataset ZIP: {ARCHIVE_PATH.stat().st_size:,} bytes")
    print(f"SHA-256: {archive_sha256}")

    FOLDERS = {
        "Data/Normal": ("Normal", "N"),
        "Data/Tumor/glioma_tumor": ("Glioma", "G"),
        "Data/Tumor/meningioma_tumor": ("Meningioma", "M"),
        "Data/Tumor/pituitary_tumor": ("Pituitary tumor", "P"),
    }
    LABELS = [label for label, _ in FOLDERS.values()]
    VARIANTS = {"original", "BR", "DA", "HF", "RO", "SP", "VF"}
    NAME_PATTERN = re.compile(r"([NGMP]_\d+)(?:_([A-Z]+)_)?")
    records = []
    thumbnails = {}
    unreadable = []

    with ZipFile(ARCHIVE_PATH) as archive:
        for member in sorted(archive.namelist()):
            path = PurePosixPath(member)
            if path.suffix.lower() != ".jpg":
                continue

            label, prefix = FOLDERS[str(path.parent)]
            match = NAME_PATTERN.fullmatch(path.stem)
            if match is None or not match[1].startswith(prefix + "_"):
                raise ValueError(f"Unexpected image name: {member}")
            family_id = match[1]
            variant = match[2] or "original"
            if variant not in VARIANTS:
                raise ValueError(f"Unexpected augmentation suffix: {member}")

            data = archive.read(member)
            try:
                with Image.open(BytesIO(data)) as image:
                    image.load()
                    width, height = image.size
                    if variant == "original":
                        gray = image.convert("L").resize((64, 64), Image.Resampling.BILINEAR)
                        thumbnails[family_id] = np.asarray(gray, dtype=np.float32)
            except OSError:
                unreadable.append(member)
                continue

            records.append({
                "path": member, "label": label, "family_id": family_id,
                "variant": variant, "sha256": sha256(data).hexdigest(),
                "width": width, "height": height,
            })

    files = pd.DataFrame(records).sort_values("path").reset_index(drop=True)
    if files.empty or files.duplicated(["family_id", "variant"]).any():
        raise ValueError("Expected exactly one file per image-family and variant combination.")
    if not files.groupby("family_id")["variant"].agg(set).map(lambda names: names == VARIANTS).all():
        raise ValueError("One or more image families are incomplete for this archive version.")
    originals = files.loc[files["variant"].eq("original")].copy()
    original_duplicate_copies = int(originals["sha256"].duplicated().sum())
    cross_family_hashes = int(files.groupby("sha256")["family_id"].nunique().gt(1).sum())

    file_counts = files.groupby("label").size().rename("All JPG files")
    original_counts = originals.groupby("label").size().rename("Original filenames")
    audit_counts = pd.concat([original_counts, file_counts], axis=1).reindex(LABELS)
    display(audit_counts.assign(**{"Augmented files": audit_counts["All JPG files"] - audit_counts["Original filenames"]}))
    print(f"JPG files: {len(files):,} | Image families: {len(originals):,} | Unreadable files: {len(unreadable)}")
    print(f"Additional byte-identical originals: {original_duplicate_copies:,}")
    print(f"Identical byte hashes found in distinct filename families: {cross_family_hashes:,}")

    originals["is_224_square"] = originals["width"].eq(224) & originals["height"].eq(224)
    size_audit = pd.crosstab(originals["label"], originals["is_224_square"]).reindex(LABELS)
    display(size_audit.rename(columns={False: "Other dimensions", True: "224 × 224"}))

    MAX_HASH_DISTANCE = 4
    MIN_SIMILARITY = 0.985

    family_ids = sorted(thumbnails)
    parent = dict(zip(family_ids, family_ids))


    def find_group(family_id):
        while parent[family_id] != family_id:
            parent[family_id] = parent[parent[family_id]]
            family_id = parent[family_id]
        return family_id


    def join_groups(first, second):
        left, right = sorted((find_group(first), find_group(second)))
        parent[right] = left


    for family_list in files.groupby("sha256", sort=False)["family_id"].unique():
        for related in family_list[1:]:
            join_groups(family_list[0], related)

    hashes = []
    pixels = np.stack([thumbnails[family_id].ravel() for family_id in family_ids])
    pixels -= pixels.mean(axis=1, keepdims=True)
    pixel_norms = np.linalg.norm(pixels, axis=1, keepdims=True)
    pixels /= np.where(pixel_norms == 0, 1, pixel_norms)

    for family_id in family_ids:
        miniature = Image.fromarray(thumbnails[family_id]).resize((9, 8), Image.Resampling.BILINEAR)
        grid = np.asarray(miniature)
        hashes.append((grid[:, 1:] > grid[:, :-1]).ravel())

    hash_matrix = np.stack(hashes)
    screened_pairs = []
    for row, family_id in enumerate(family_ids):
        distances = np.count_nonzero(hash_matrix[row + 1:] != hash_matrix[row], axis=1)
        candidates = np.flatnonzero(distances <= MAX_HASH_DISTANCE) + row + 1
        similarities = np.einsum("ij,j->i", pixels[candidates], pixels[row])

        for other, similarity in zip(candidates, similarities):
            if similarity >= MIN_SIMILARITY:
                other_id = family_ids[other]
                screened_pairs.append({
                    "family_id": family_id, "related_family_id": other_id,
                    "hash_distance": int(distances[other - row - 1]),
                    "correlation": float(similarity),
                })
                join_groups(family_id, other_id)

    group_by_family = {family_id: find_group(family_id) for family_id in family_ids}
    files["group_id"] = files["family_id"].map(group_by_family)
    originals["group_id"] = originals["family_id"].map(group_by_family)
    group_label_counts = originals.groupby("group_id")["label"].nunique()
    conflicting_groups = set(group_label_counts[group_label_counts > 1].index)
    benchmark = originals.loc[~originals["group_id"].isin(conflicting_groups)].copy()
    benchmark = benchmark.drop_duplicates("sha256").reset_index(drop=True)

    print(f"Screened near-duplicate pairs: {len(screened_pairs):,}")
    print(f"Groups with conflicting labels: {len(conflicting_groups):,}")
    print(f"Retained original images: {len(benchmark):,} across {benchmark['group_id'].nunique():,} groups")

    def make_holdout(frame, seed):
        splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
        return next(splitter.split(frame, frame["label"], frame["group_id"]))


    development_indices, test_indices = make_holdout(benchmark, RANDOM_SEED)
    development = benchmark.iloc[development_indices]
    train_positions, validation_positions = make_holdout(development, RANDOM_SEED + 1)

    benchmark["split"] = "test"
    benchmark.loc[development.index[train_positions], "split"] = "train"
    benchmark.loc[development.index[validation_positions], "split"] = "validation"
    splits_by_group = benchmark.set_index("group_id")["split"].to_dict()
    files["split"] = files["group_id"].map(splits_by_group).fillna("excluded")

    split_order = ["train", "validation", "test"]
    split_counts = pd.crosstab(benchmark["label"], benchmark["split"]).reindex(
        index=LABELS, columns=split_order, fill_value=0
    )
    active_files = files.loc[files["split"].ne("excluded")]

    if benchmark["sha256"].duplicated().any():
        raise ValueError("The benchmark still contains byte-identical originals.")
    if benchmark.groupby("group_id")["split"].nunique().gt(1).any():
        raise ValueError("An image group crosses train, validation, or test.")
    if active_files.groupby("sha256")["split"].nunique().gt(1).any():
        raise ValueError("Identical files occur in multiple splits.")
    if not split_counts.gt(0).all().all():
        raise ValueError("Every split must contain all four classes.")
    if not benchmark.loc[benchmark.index[test_indices], "split"].eq("test").all():
        raise ValueError("The held-out test assignment changed unexpectedly.")

    display(split_counts.assign(Total=split_counts.sum(axis=1)))
    display(pd.DataFrame({"Count": split_counts.sum(), "Share (%)": (100 * split_counts.sum() / len(benchmark)).round(1)}))
    print("Verified: every split has four classes, and detected groups and identical files stay within one split.")

    figure, axes = plt.subplots(1, len(LABELS), figsize=(10, 3))
    train_originals = benchmark.loc[benchmark["split"].eq("train")]
    with ZipFile(ARCHIVE_PATH) as archive:
        for axis, label in zip(axes, LABELS):
            sample = train_originals.loc[train_originals["label"].eq(label)].iloc[0]
            with Image.open(BytesIO(archive.read(sample["path"]))) as image:
                axis.imshow(image.convert("L"), cmap="gray")
            axis.set_title(label)
            axis.axis("off")

    figure.suptitle("Example original images from the training split")
    figure.tight_layout()
    figure.savefig(OUTPUT_DIR / "training_examples.png", dpi=150)
    plt.close(figure)

    files.to_csv(OUTPUT_DIR / "archive_manifest.csv", index=False)
    benchmark.to_csv(OUTPUT_DIR / "benchmark_split.csv", index=False)
    near_pair_columns = ["family_id", "related_family_id", "hash_distance", "correlation"]
    pd.DataFrame(screened_pairs, columns=near_pair_columns).to_csv(
        OUTPUT_DIR / "near_duplicate_pairs.csv", index=False
    )

    metadata = {
        "dataset": DATASET,
        "archive_sha256": archive_sha256,
        "jpg_files": len(files),
        "original_filenames": len(originals),
        "unreadable_files": unreadable,
        "additional_identical_originals": original_duplicate_copies,
        "cross_family_exact_hashes": cross_family_hashes,
        "screened_near_duplicate_pairs": len(screened_pairs),
        "conflicting_groups": sorted(conflicting_groups),
        "benchmark_originals": len(benchmark),
        "split_seed": RANDOM_SEED,
        "near_duplicate_thresholds": {"hash_distance_max": MAX_HASH_DISTANCE, "correlation_min": MIN_SIMILARITY},
        "split_counts": {split: int(count) for split, count in split_counts.sum().items()},
    }
    (OUTPUT_DIR / "audit_summary.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Saved the manifest, split assignments, duplicate pairs, and audit summary in {OUTPUT_DIR}.")

    from time import perf_counter

    import sklearn
    import skimage
    from skimage.feature import graycomatrix, graycoprops, hog, local_binary_pattern
    from sklearn.metrics import (
        ConfusionMatrixDisplay, accuracy_score, classification_report, f1_score,
    )
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import LinearSVC
    from threadpoolctl import threadpool_limits
    from torchvision.models import ResNet50_Weights, resnet50

    torch.set_num_threads(4)
    torch.manual_seed(RANDOM_SEED)
    weights = ResNet50_Weights.IMAGENET1K_V2
    encoder = resnet50(weights=None)
    encoder.load_state_dict(weights.get_state_dict(
        model_dir=str(WEIGHTS_DIR), map_location="cpu", check_hash=True, weights_only=True,
    ))
    encoder.fc = torch.nn.Identity()
    encoder.requires_grad_(False)
    encoder.eval().to(device, memory_format=torch.channels_last)

    weight_transform = weights.transforms()
    mean = torch.tensor(weight_transform.mean, device=device).view(1, 3, 1, 1)
    std = torch.tensor(weight_transform.std, device=device).view(1, 3, 1, 1)
    MODEL_NAMES = ("Handcrafted", "ResNet50", "Fusion")
    FEATURE_BATCH_SIZE = 24
    FEATURE_CACHE = Path("feature_cache")
    FEATURE_CACHE.mkdir(exist_ok=True)


    def load_rgb(archive, path):
        with Image.open(BytesIO(archive.read(path))) as image:
            resized = image.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
            return np.asarray(resized, dtype=np.uint8)


    def handcrafted_features(rgb):
        grayscale = Image.fromarray(rgb).convert("L").resize((112, 112), Image.Resampling.BILINEAR)
        gray = np.asarray(grayscale, dtype=np.uint8)
        edge_features = hog(
            gray, orientations=9, pixels_per_cell=(16, 16),
            cells_per_block=(2, 2), block_norm="L2-Hys",
        )
        matrix = graycomatrix(
            gray // 16, distances=[1, 3], angles=[0, np.pi / 4, np.pi / 2, 3 * np.pi / 4],
            levels=16, symmetric=True, normed=True,
        )
        properties = ("contrast", "dissimilarity", "homogeneity", "energy", "correlation", "ASM")
        texture_features = np.concatenate([graycoprops(matrix, prop).ravel() for prop in properties])
        patterns = local_binary_pattern(gray, P=8, R=1, method="uniform")
        pattern_counts = np.bincount(patterns.astype(int).ravel(), minlength=10)
        local_features = pattern_counts / pattern_counts.sum()
        return np.concatenate([edge_features, texture_features, local_features]).astype(np.float32)


    @torch.inference_mode()
    def deep_features(images):
        batch = torch.from_numpy(np.stack(images)).permute(0, 3, 1, 2)
        batch = batch.to(device=device, dtype=torch.float32, memory_format=torch.channels_last) / 255.0
        normalized = (batch - mean) / std
        return encoder(normalized).cpu().numpy()


    def extract_features(paths, cache_name):
        fingerprint = sha256()
        for value in (
            archive_sha256, str(weights), "features-224-112-v2",
            device.type, DEVICE_NAME, torch.version.cuda or "",
            torch.__version__, torchvision.__version__, skimage.__version__, *paths,
        ):
            fingerprint.update(value.encode("utf-8") + bytes([0]))
        cache_path = FEATURE_CACHE / f"{cache_name}_{fingerprint.hexdigest()[:20]}.npz"
        if cache_path.is_file():
            print(f"{cache_name}: loaded cached features for {device}")
            with np.load(cache_path) as cache:
                return {"Handcrafted": cache["handcrafted"], "ResNet50": cache["deep"]}

        hand_rows = []
        deep_rows = []
        with ZipFile(ARCHIVE_PATH) as archive:
            for start in range(0, len(paths), FEATURE_BATCH_SIZE):
                images = [load_rgb(archive, path) for path in paths[start:start + FEATURE_BATCH_SIZE]]
                hand_rows.extend(handcrafted_features(image) for image in images)
                deep_rows.append(deep_features(images))
                if start % (25 * FEATURE_BATCH_SIZE) == 0:
                    print(f"{cache_name}: encoded {min(start + len(images), len(paths)):,}/{len(paths):,}")

        handcrafted = np.stack(hand_rows)
        deep = np.concatenate(deep_rows)
        assert len(handcrafted) == len(deep) == len(paths)
        assert np.isfinite(handcrafted).all() and np.isfinite(deep).all()
        np.savez(cache_path, handcrafted=handcrafted, deep=deep)
        return {"Handcrafted": handcrafted, "ResNet50": deep}

    development_frame = benchmark.loc[benchmark["split"].ne("test")].reset_index(drop=True)
    development_features = extract_features(development_frame["path"].tolist(), "development")
    training_rows = np.flatnonzero(development_frame["split"].eq("train"))
    validation_rows = np.flatnonzero(development_frame["split"].eq("validation"))
    y_development = development_frame["label"].to_numpy()
    C_OPTIONS = (0.1, 1.0, 10.0, 100.0, 1000.0)


    def transform_features(feature_data, method, scalers):
        branches = []
        for name, scaler in scalers.items():
            scaled = scaler.transform(feature_data[name])
            branches.append(scaled / np.sqrt(scaled.shape[1]))
        return np.concatenate(branches, axis=1) if method == "Fusion" else branches[0]


    def fit_scalers(feature_data, method):
        branches = ("Handcrafted", "ResNet50") if method == "Fusion" else (method,)
        return {branch: StandardScaler().fit(feature_data[branch]) for branch in branches}


    def select_rows(feature_data, rows):
        return {branch: values[rows] for branch, values in feature_data.items()}


    def fit_svm(features, labels, penalty):
        classifier = LinearSVC(
            C=penalty, class_weight="balanced", dual=False, tol=1e-3,
            max_iter=2000, random_state=RANDOM_SEED,
        )
        with threadpool_limits(limits=4):
            classifier.fit(features, labels)
        return classifier


    models = {}
    validation_results = []
    training_features = select_rows(development_features, training_rows)
    validation_features = select_rows(development_features, validation_rows)
    for method in MODEL_NAMES:
        scalers = fit_scalers(training_features, method)
        train_matrix = transform_features(training_features, method, scalers)
        validation_matrix = transform_features(validation_features, method, scalers)
        best_score = -1
        for penalty in C_OPTIONS:
            classifier = fit_svm(train_matrix, y_development[training_rows], penalty)
            predicted = classifier.predict(validation_matrix)
            score = f1_score(y_development[validation_rows], predicted, average="macro")
            validation_results.append({"Model": method, "C": penalty, "Validation macro-F1": score})
            if score > best_score:
                best_score = score
                models[method] = (scalers, classifier)
        print(f"{method}: completed validation search")

    validation_table = pd.DataFrame(validation_results)
    selected_settings = pd.DataFrame([
        {"Model": method, "Selected C": classifier.C} for method, (_, classifier) in models.items()
    ])
    display(selected_settings.merge(validation_table, left_on=["Model", "Selected C"], right_on=["Model", "C"]).drop(columns="C"))

    SAMPLES_PER_CLASS_VARIANT = 4
    variants_for_diagnostic = sorted(VARIANTS - {"original"})
    diagnostic_rng = np.random.default_rng(RANDOM_SEED + 23)
    original_hashes = set(benchmark["sha256"])
    original_paths = set(development_frame.loc[training_rows, "path"])
    family_labels = development_frame.set_index("family_id")[["path", "label", "split"]]
    diagnostic_pairs = []
    used_groups = set()
    used_hashes = set()

    eligible = files.loc[
        files["variant"].ne("original")
        & files["family_id"].isin(family_labels.index)
        & ~files["sha256"].isin(original_hashes)
    ].copy()


    def matched_copy(label, variant, split):
        candidates = eligible.loc[
            eligible["label"].eq(label) & eligible["variant"].eq(variant)
            & eligible["split"].eq(split)
            & ~eligible["group_id"].isin(used_groups)
            & ~eligible["sha256"].isin(used_hashes)
        ]
        if candidates.empty:
            raise ValueError(f"Insufficient distinct groups for {label}, {variant}, {split}.")
        row = candidates.iloc[int(diagnostic_rng.integers(len(candidates)))]
        used_groups.add(row["group_id"])
        used_hashes.add(row["sha256"])
        return row


    for label in LABELS:
        for variant in variants_for_diagnostic:
            for _ in range(SAMPLES_PER_CLASS_VARIANT):
                exposed = matched_copy(label, variant, "validation")
                control = matched_copy(label, variant, "train")
                diagnostic_pairs.append({
                    "label": label, "variant": variant, "exposed_path": exposed["path"],
                    "control_path": control["path"], "control_group": control["group_id"],
                    "exposed_original": family_labels.loc[exposed["family_id"], "path"],
                })

    pairs_table = pd.DataFrame(diagnostic_pairs)
    donor_groups = set(pairs_table["control_group"])
    base_rows = np.flatnonzero(
        development_frame["path"].isin(original_paths) & ~development_frame["group_id"].isin(donor_groups)
    )
    exposure_mask = development_frame.loc[validation_rows, "path"].isin(pairs_table["exposed_original"]).to_numpy()
    assert exposure_mask.sum() == len(pairs_table)
    assert len(used_groups) == len(used_hashes) == 2 * len(pairs_table)
    assert not set(development_frame.loc[base_rows, "group_id"]) & donor_groups

    diagnostic_paths = pairs_table["control_path"].tolist() + pairs_table["exposed_path"].tolist()
    diagnostic_features = extract_features(diagnostic_paths, "diagnostic")
    diagnostic_base = select_rows(development_features, base_rows)
    diagnostic_targets = np.concatenate([y_development[base_rows], pairs_table["label"]])
    diagnostic_results = []
    for arm, extra_rows in {
        "Grouped control": slice(0, len(pairs_table)),
        "Augmented-copy overlap": slice(len(pairs_table), None),
    }.items():
        arm_features = {
            branch: np.concatenate([diagnostic_base[branch], array[extra_rows]])
            for branch, array in diagnostic_features.items()
        }
        for method in MODEL_NAMES:
            scalers = fit_scalers(arm_features, method)
            classifier = fit_svm(
                transform_features(arm_features, method, scalers), diagnostic_targets, models[method][1].C
            )
            prediction = classifier.predict(transform_features(validation_features, method, scalers))
            expected = y_development[validation_rows]
            diagnostic_results.append({
                "Model": method, "Condition": arm,
                "Training originals": len(base_rows), "Training augmentations": len(pairs_table),
                "Matched validation macro-F1": f1_score(expected[exposure_mask], prediction[exposure_mask], average="macro"),
                "Full validation macro-F1": f1_score(expected, prediction, average="macro"),
            })

    diagnostic_table = pd.DataFrame(diagnostic_results)
    display(diagnostic_table.round(4))

    test_frame = benchmark.loc[benchmark["split"].eq("test")].reset_index(drop=True)
    test_features = extract_features(test_frame["path"].tolist(), "test")
    y_test = test_frame["label"].to_numpy()
    predictions = {}
    test_metrics = []
    class_metrics = []
    figure, axes = plt.subplots(1, 3, figsize=(15, 4.5), layout="constrained")

    for method, axis in zip(MODEL_NAMES, axes):
        scalers, classifier = models[method]
        prediction = classifier.predict(transform_features(test_features, method, scalers))
        predictions[method] = prediction
        test_metrics.append({
            "Model": method, "Accuracy": accuracy_score(y_test, prediction),
            "Macro-F1": f1_score(y_test, prediction, average="macro"), "Test images": len(y_test),
        })
        report = classification_report(y_test, prediction, labels=LABELS, output_dict=True, zero_division=0)
        for label in LABELS:
            class_metrics.append({"Model": method, "Class": label, **report[label]})
        ConfusionMatrixDisplay.from_predictions(
            y_test, prediction, labels=LABELS, display_labels=["Normal", "Glioma", "Meningioma", "Pituitary"],
            ax=axis, colorbar=False, cmap="Blues", xticks_rotation=30,
        )
        axis.set_title(method)

    test_table = pd.DataFrame(test_metrics)
    class_table = pd.DataFrame(class_metrics)
    display(test_table.round(4))
    display(class_table.round(4))
    figure.savefig(OUTPUT_DIR / "confusion_matrices.png", dpi=150)
    plt.close(figure)

    bootstrap_rng = np.random.default_rng(RANDOM_SEED + 40)
    test_groups = list(test_frame.groupby("group_id", sort=True).indices.values())
    bootstrap_scores = []
    for _ in range(1000):
        sampled = bootstrap_rng.integers(len(test_groups), size=len(test_groups))
        sampled_rows = np.concatenate([test_groups[group] for group in sampled])
        actual = y_test[sampled_rows]
        fusion_score = f1_score(actual, predictions["Fusion"][sampled_rows], labels=LABELS, average="macro")
        deep_score = f1_score(actual, predictions["ResNet50"][sampled_rows], labels=LABELS, average="macro")
        bootstrap_scores.append(fusion_score - deep_score)

    lookup = test_table.set_index("Model")["Macro-F1"]
    fusion_difference = float(lookup["Fusion"] - lookup["ResNet50"])
    interval = np.quantile(bootstrap_scores, [0.025, 0.975])
    print(f"Fusion minus ResNet50 macro-F1: {fusion_difference:+.4f} (95% group bootstrap interval {interval[0]:+.4f} to {interval[1]:+.4f})")

    timing_frame = pd.concat([
        test_frame.loc[test_frame["label"].eq(label)].sample(8, random_state=RANDOM_SEED)
        for label in LABELS
    ]).sample(frac=1, random_state=RANDOM_SEED)
    timing_paths = timing_frame["path"].tolist()
    timing_rows = []


    def predict_one(archive, path, method):
        rgb = load_rgb(archive, path)
        scalers, classifier = models[method]
        feature_data = {}
        if method in ("Handcrafted", "Fusion"):
            feature_data["Handcrafted"] = handcrafted_features(rgb)[None, :]
        if method in ("ResNet50", "Fusion"):
            feature_data["ResNet50"] = deep_features([rgb])
        return classifier.predict(transform_features(feature_data, method, scalers))[0]


    with ZipFile(ARCHIVE_PATH) as archive, threadpool_limits(limits=4):
        for method in MODEL_NAMES:
            for path in timing_paths[:3]:
                predict_one(archive, path, method)
            durations_ms = []
            uses_cuda = device.type == "cuda" and method in ("ResNet50", "Fusion")
            for path in timing_paths:
                if uses_cuda:
                    torch.cuda.synchronize(device)
                start = perf_counter()
                predict_one(archive, path, method)
                if uses_cuda:
                    torch.cuda.synchronize(device)
                durations_ms.append((perf_counter() - start) * 1000.0)
            timing_rows.append({
                "Model": method, "Images timed": len(durations_ms),
                "Median ms / image": np.median(durations_ms),
                "P90 ms / image": np.quantile(durations_ms, 0.90),
            })

    timing_table = pd.DataFrame(timing_rows)
    print(f"ResNet50 feature device: {device} ({DEVICE_NAME}) | CPU thread limit: 4")
    display(timing_table.round(2))

    prediction_table = test_frame[["path", "label", "group_id"]].assign(**predictions)
    tables_to_save = {
        "test_metrics": test_table, "test_per_class": class_table, "test_predictions": prediction_table,
        "validation_model_selection": validation_table, "overlap_diagnostic": diagnostic_table,
        "overlap_pairs": pairs_table, "prediction_time": timing_table,
    }
    for name, table in tables_to_save.items():
        table.to_csv(OUTPUT_DIR / f"{name}.csv", index=False)

    environment = {
        "device": str(device), "device_name": DEVICE_NAME, "torch": str(torch.__version__),
        "torch_cuda_version": torch.version.cuda,
        "torchvision": str(torchvision.__version__), "scikit_learn": sklearn.__version__,
        "scikit_image": skimage.__version__, "weights": str(weights),
        "fusion_minus_resnet50_macro_f1": fusion_difference,
        "paired_group_bootstrap_95pct": [float(value) for value in interval],
    }
    (OUTPUT_DIR / "model_run.json").write_text(json.dumps(environment, indent=2), encoding="utf-8")
    print(f"Saved test predictions, scores, diagnostic results, and timing to {OUTPUT_DIR}.")

    EXAMPLE_INDEX = 0
    example = test_frame.iloc[EXAMPLE_INDEX]
    example_rows = []
    with ZipFile(ARCHIVE_PATH) as archive:
        preview = load_rgb(archive, example["path"])
        for method in MODEL_NAMES:
            predicted = predict_one(archive, example["path"], method)
            example_rows.append({
                "Model": method, "Predicted class": predicted,
                "Dataset label": example["label"], "Matches label": predicted == example["label"],
            })

    figure, axis = plt.subplots(figsize=(3, 3))
    axis.imshow(preview)
    axis.set_title(f"Test example {EXAMPLE_INDEX}")
    axis.axis("off")
    figure.savefig(OUTPUT_DIR / "sample_prediction.png", dpi=150)
    plt.close(figure)
    display(pd.DataFrame(example_rows))


if __name__ == "__main__":
    main()
