# 用 Tableau Public 网页版手工做一页看板

数据文件是 `tableau/city_feedback.csv`，只有合计数。各列的意思：`part` 是第几块内容，`month` 是月份，`topic` 是问题类别，`result` 是结果，`total` 是件数。天数按日历天算。

小窍门：直接从左边数据栏往图里拖经常失败。先**双击**字段让它进到图里，再把图上方的小药丸拖到「标记（Marks）」卡片或「筛选器（Filters）」。

1. 登录 public.tableau.com，点 Create，再点 Web Authoring。在弹出的窗口里选 Files，上传 `city_feedback.csv`。
2. 看一眼数据页：`Month` 应该是日期，`Total` 应该是数字。没问题就点下面的 Sheet 标签。
3. 第一张图「等多久」：依次双击 `Total`、`Topic`、`Result`、`Part`。把 `Topic` 放在 Rows，把 `Total` 放在 Columns，标记类型选 Bar。
4. 把 `Part` 药丸拖到 Filters，只勾 `1 Waiting`。把 `Result` 药丸拖到标记卡片的 Color。
5. 点 `Result` 药丸右边的小箭头，选 Show Filter。右边会出现一列勾选框，去掉这两个：`5 Apart: closed in the same second` 和 `6 Apart: closed before opened`。它们不算等待时间。
6. 点 `Total` 药丸右边的小箭头，选 Quick Table Calculation，再选 Percent of Total；再点一次小箭头，选 Compute Using，再选 `Result`。每一条就都是百分之百。
7. 对一下数：鼠标放在 Street lights 的 `1 Closed within 10 days` 上，应显示 64.0% 左右（Tableau 会多显示一位小数，下同）。对不上就回到上面三步检查筛选。
8. 在 Sheet 标签上点右键，选 Duplicate，得到第二张图「有没有在期限内关闭」：`Part` 改成只勾 `2 Time limit`，`Result` 只留 `1 Closed within the limit` 和 `2 After the limit`。Road condition 的期限内比例应是 88.4% 左右。这张图里没有 Street lights 和 Traffic signals，Road condition 里也不含街道坑洞，因为城市的期限表里没有这三类。在图的标题下面写一句：Street potholes, signals and street lights are not in the city's table of limits. A limit can be for the first action.
9. 再复制第一张图，得到第三张图「关闭说明怎么写」：`Part` 改成只勾 `3 Closing note`，`Result` 全部勾上。Sidewalks and curbs 的 `Says the problem was fixed` 应是 2.5% 左右；Street lights 整条都是 `Only points to a website`。
10. 第四张图「为什么不满意」：新建一页，双击 `Total`、`Result`、`Part`，把 `Result` 放在 Rows。`Part` 拖到 Filters，只勾 `4 Why unhappy`，再点排序按钮从大到小排。最长的一条 `Not fixed, please reopen` 应是 1,468。
11. 新建 Dashboard，依次双击四张图放进去。标题写 Where city requests wait, and why people stay unhappy。
12. 在底部加一个 Text，写上：Source: NYC Open Data, fetched 25 December 2026. Closed does not mean fixed. The survey does not cover street potholes, signals or street lights (61% of requests).
13. 新加坡那部分不放进这个数据文件：新加坡公共交通理事会的网页只允许为研究和评论作合理引用，不能把它的数字当数据再发布，而发布后的看板任何人都能下载数据。所以只加一个链接：在看板里再加一个 Text，写上 Why New York, and what riders in Singapore and New York are least happy with，后面贴上仓库里 `docs/singapore.md` 的网址。不要上传 `docs/riders.png`，也不要手工把新加坡的数字敲进看板。
14. 点右上角的 Publish。注意：发布后任何人都能看到，先把四张图的数字再对一遍。
