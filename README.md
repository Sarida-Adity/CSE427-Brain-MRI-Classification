# Brain MRI Classification with Feature Fusion

This CSE427 project tests whether combining handcrafted and deep image features improves four-class brain MRI classification. The four labels are **Normal**, **Glioma**, **Meningioma**, and **Pituitary Tumor**.

## Dataset and evaluation

The original archive contains 21,672 JPEG files, including augmented copies. The audit retained 2,962 original images after removing byte-identical originals and excluding groups with conflicting labels. Detected duplicate and near-duplicate images were assigned to the same group before splitting. The resulting split contains **1,895 training**, **474 validation**, and **593 test** images. [Crystal Clean Brain Tumors MRI Dataset on Kaggle](https://www.kaggle.com/datasets/mohammadhossein77/brain-tumors-dataset/data)

Each pipeline uses a Linear SVM. The handcrafted pipeline uses GLCM, HOG, and LBP. The deep pipeline uses features from a pretrained ResNet50 with fixed weights. The fusion pipeline concatenates the two feature sets after scaling. All three use the same split, and the SVM regularization setting is selected on validation data.

A separate experiment tests what happens when augmented copies of validation images are included in training. The held-out test set is excluded from that experiment.

## Results

The values below come from the saved notebook run on the same 593 test images. ResNet50 feature extraction used an NVIDIA GeForce RTX 5060 Ti. The timing measures the median end-to-end time per image on 32 test images, including image loading, preprocessing, feature extraction, and prediction.

| Model | Test accuracy | Test macro-F1 | Median time per image |
| --- | ---: | ---: | ---: |
| Handcrafted + Linear SVM | 81.79% | 81.14% | 4.15 ms |
| ResNet50 + Linear SVM | 83.81% | 84.17% | 7.27 ms |
| Fusion + Linear SVM | 87.02% | 86.93% | 11.65 ms |

Fusion gained **2.76 percentage points in macro-F1** over ResNet50 features alone and took **4.38 ms more per image** in this run. The largest gain in correct predictions was for Meningioma, where the count increased from 127 to 142 out of 182.

## Run the project

1. Use Python 3.12 and install a compatible pair of PyTorch and torchvision for your CPU or GPU. [PyTorch installation guide](https://pytorch.org/get-started/locally/)
2. In the project folder, install the remaining dependencies and run the script.

   ```bash
   python -m pip install numpy pandas pillow matplotlib scikit-learn scikit-image threadpoolctl
   python CSE427_Brain_MRI_Classification.py
   ```

The first run downloads the dataset and pretrained ResNet50 weights if needed. To use a dataset ZIP you already have, save it as `crystal_clean.zip` in the working directory. The code can run on CPU or CUDA and writes metrics, predictions, and plots to `audit_outputs/`.

- [Standalone Python script](CSE427_Brain_MRI_Classification.py)
- [Jupyter notebook with saved results](CSE427_Brain_MRI_Dataset_Audit.ipynb)

## Limitations

The results describe an image-level benchmark on one dataset. Patient IDs were unavailable for verifying patient-level separation. All original Normal files were 224 × 224 pixels, while the original tumor files had other dimensions. Shared resizing standardizes the input shape, but differences in source preparation can still leave visual cues.
