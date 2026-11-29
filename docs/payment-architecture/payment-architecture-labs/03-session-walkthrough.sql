-- SQL 阅读与手工演练材料，仅在自己创建的临时测试数据库执行。
-- 自动化版本见 postgres_experiments.py；其中包含完整连接同步和断言。

-- 初始化（一个连接执行；整个实验期间不要让其他测试写此表）
CREATE TABLE funds(id text PRIMARY KEY, posted bigint NOT NULL, held bigint NOT NULL);
INSERT INTO funds VALUES ('merchant',10000,0);

-- 反例阶段：先分别在 A 与 B 执行，确保两边都读完后再执行后续 UPDATE。
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT posted-held AS available FROM funds WHERE id='merchant';
-- A 与 B 都看到 10000，两个事务都保持打开。

-- 先在 A 执行并提交，再在 B 执行相同语句并提交：
UPDATE funds SET held=held+8000 WHERE id='merchant';
COMMIT;
-- 两边执行后，用第三个连接核对：held=16000，available=-6000。
SELECT held,posted-held AS available FROM funds;

-- 正确阶段：前一阶段两个事务均结束后重置。
-- 本阶段依靠 UPDATE 自身取得的行锁与余额条件，不使用 version 或预先 SELECT FOR UPDATE。
UPDATE funds SET held=0;
-- A 执行以下事务，但先不要 COMMIT：
BEGIN ISOLATION LEVEL READ COMMITTED;
UPDATE funds SET held=held+8000
WHERE id='merchant' AND posted-held>=8000 RETURNING id;
-- B 在自己的 BEGIN 后执行同一 UPDATE，应当等待 A。
-- 然后 A COMMIT，B 继续返回 0 行，再由 B COMMIT。
-- 第三个连接核对：held=8000，available=2000。
-- 不要把此说明文件整体执行，当作已经产生两连接并发。
