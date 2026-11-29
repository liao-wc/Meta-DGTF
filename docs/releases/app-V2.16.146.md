# Meta-DGTF App V2.16.146

## 新增

- Super Agent 直连 run 记录新增 `meta` / `planner_arm` / `planner_model`，
  前端与 API 可直接看到本次动作由本地还是云端规划器产生。

## 背景

云端臂已用 .env Key 实测；此前 UI unified run 只记录最终结果，
无法从 run 记录判断 planner 归属。

## 兼容性

- 只增加字段，不改现有字段语义。