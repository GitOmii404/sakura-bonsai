from setuptools import setup, find_packages

setup(
    name="sakura-bonsai",
    version="1.0.0",
    author="GitOmii404",
    author_email="ommagar414@gmail.com",
    url="https://github.com/GitOmii404/sakura-bonsai",
    license="GPL-3.0",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    package_data={"sakura_bonsai": ["assets/*.png", "assets/*.json"]},
    include_package_data=True,
    install_requires=[
        "Pillow>=9.0.0",
        "numpy>=1.20.0"
    ],
    entry_points={
        "console_scripts": [
            "sakura-bonsai=sakura_bonsai.cli:main",
        ],
    },
)
