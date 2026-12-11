"""Analysis code of the research write-up (stage W1; SPEC I7, FACTS F-33 to F-38).

``holdout``      which backgrounds and vessel hulls are held out of the write-up's model
``fit``          training of that model on the remaining backgrounds and hulls
``controlled``   known additions on held-out backgrounds: sets, metrics and calibration
``uncertainty``  bootstrap weights that respect repeated observations
``realdata``     unaugmented held-out windows: selection, summaries and the site proxies
``perturb``      ablations of the inputs and perturbed additions (controls)
``interpret``    which bands and minutes drive a prediction

The scripts under ``writeup/code/`` call these modules; every figure and table of the
write-up is rebuilt by ``./run python writeup/code/run_all.py``.
"""
