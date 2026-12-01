# Sample CausalTwin explanations (unseen test week)

## Normal (minute 1000)

- Predicted failure rate over the next 30 min: 1.4% of minutes. Target: 5.0% or less.
- No action needed: risk is already at or below target.
- Not worth changing: Changing mixer speed has only a tiny effect on failure right now.
- Not worth changing: Exhaust fan speed is driven by oven temperature, but has no causal path to failure. Its correlation with failure comes from that shared cause, so changing it does nothing.

## Heater Drift (minute 2500)

- Predicted failure rate over the next 30 min: 35% of minutes. Target: 5.0% or less.
- Hidden cause detected: oven temperature has been running about 12.3 °C above what its known causes explain for the last hour (z = 5.3). Something not measured is pushing it (e.g. a controller or sensor fault). The twin assumes it continues.
- Recommended: Lower oven temperature by 8%. Predicted risk 35% → 4.1% (-31.1 percentage points).
- Not worth changing: Exhaust fan speed is driven by oven temperature, but has no causal path to failure. Its correlation with failure comes from that shared cause, so changing it does nothing.
- Confidence: Medium. Causal path: oven temperature → core temp → failure (weakest link found in 75% of resampled histories). Effect range across refitted models: -33.7 to -27.3 pp. Placebo test: passed. (causal path stable (>= 80% of resamples): NO, effect range excludes zero: yes, placebo test passed: yes)

## Dry Air (minute 3600)

- Predicted failure rate over the next 30 min: 25% of minutes. Target: 5.0% or less.
- Recommended: Lower oven temperature by 5%. Predicted risk 25% → 4.3% (-20.9 percentage points).
- Not worth changing: Exhaust fan speed is driven by oven temperature, but has no causal path to failure. Its correlation with failure comes from that shared cause, so changing it does nothing.
- Confidence: Medium. Causal path: oven temperature → core temp → failure (weakest link found in 75% of resampled histories). Effect range across refitted models: -22.5 to -18.7 pp. Placebo test: passed. (causal path stable (>= 80% of resamples): NO, effect range excludes zero: yes, placebo test passed: yes)

## Bearing Wear (minute 8000)

- Predicted failure rate over the next 30 min: 25% of minutes. Target: 5.0% or less.
- Best available mitigation: Lower oven temperature by 10% and lower conveyor speed by 15%. Predicted risk 25% → 6.7% (-18.4 percentage points).
- No combination of settings within safe limits reaches the target.
- Root cause: vibration is abnormal (z = +2.1) while its known causes (motor current) are normal. The problem is outside the controllable settings, most likely equipment condition. Recommend inspection/maintenance of the vibration source; use the mitigation above only as a stop-gap.
- Not worth changing: Changing mixer speed has only a tiny effect on failure right now.
- Not worth changing: Exhaust fan speed is driven by oven temperature, but has no causal path to failure. Its correlation with failure comes from that shared cause, so changing it does nothing.
- Confidence: Medium. Causal path: oven temperature → core temp → failure; conveyor speed → motor current → vibration → failure (weakest link found in 75% of resampled histories). Effect range across refitted models: -21.5 to -16.8 pp. Placebo test: passed. (causal path stable (>= 80% of resamples): NO, effect range excludes zero: yes, placebo test passed: yes)
