"""HTTP layer of the biometric service.

It only translates HTTP requests into calls to ``face_analysis`` and results into responses;
the analysis itself lives in that package (libs/face-analysis/README.md).
"""
