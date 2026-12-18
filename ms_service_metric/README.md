# vLLM服务化Prometheus数据监测工具使用指南

## 简介

vLLM服务化Prometheus数据监测工具（ms_service_metric）通过Hook扩展vLLM-Ascend的原生监测能力。您可以在推理服务运行期间开启或关闭采集，通过`/metrics`查看以下数据。

- **调度与资源使用**：各DP域的运行和等待请求数、KVCache块数及显存占用。
- **请求与执行耗时**：输入和输出Token数、首Token时延、调度和模型执行耗时。
- **自定义指标**：在YAML中指定目标函数，记录耗时、调用次数或从函数参数、返回值等获取的数值。

## 产品支持情况

> [!NOTE]
>
> 昇腾产品的具体型号，请参见《[昇腾产品形态说明](https://www.hiascend.com/document/detail/zh/Glossary/productform/hardwaredesc_0001.html)》。

<!-- npu="950" id1 -->
- Ascend 950PR&950DT系列产品：支持
<!-- end id1 -->
<!-- npu="A3" id2 -->
- Atlas A3系列产品：支持
<!-- end id2 -->
<!-- npu="910b" id3 -->
- Atlas A2系列产品：支持
<!-- end id3 -->
<!-- npu="310b" id4 -->
- Atlas 200I/500 A2推理产品：支持
<!-- end id4 -->
<!-- npu="310p" id5 -->
- Atlas推理系列产品：支持
<!-- end id5 -->
<!-- npu="910" id6 -->
- Atlas训练系列产品：不支持
<!-- end id6 -->

## 使用前准备

### 环境准备

1. 安装配套的[CANN Toolkit和算子包](https://www.hiascend.com/cann/download)，配置CANN环境变量。
2. 准备Python 3.10或更高版本，按《[vLLM-Ascend安装说明](https://vllm-ascend.readthedocs.io/en/latest/installation.html)》安装匹配的vLLM和vLLM-Ascend，确认推理服务能正常运行。
3. 执行`pip install ms_service_metric`安装监测工具。开发时也可在仓库根目录执行`pip install -e ./ms_service_metric`安装本地源码。

### 约束

- **版本配套**：部分点位依赖特定版本的函数和调用路径。请以当前安装版本为准。
- **多进程模式**：启动服务前必须设置`PROMETHEUS_MULTIPROC_DIR`，确保各进程使用同一空目录。
- **资源占用**：采集会增加运行开销，建议在相同负载下对比开启采集前后的性能。

### 第三方可视化工具说明

Grafana与Prometheus为第三方开源软件，不属于MindStudio Service Profiler或MindStudio产品发布包的组成部分，也不是本工具强制要求用户使用的唯一可视化方案。用户可根据自身环境选择Grafana、Prometheus或其他兼容的监控、可视化系统。

如选择使用Prometheus，请使用其官方维护的安全版本，并结合实际部署环境完成访问控制、网络隔离、权限配置等安全加固。

## 功能介绍

### 功能说明

通过`ms-service-metric`控制推理服务的指标采集，监测请求调度、资源使用和模型执行耗时。

### 命令格式

```bash
ms-service-metric <command> [--shm-prefix PREFIX] [--max-procs N]
```

`<command>`为必选命令，方括号内为可选参数，详见[参数说明](#参数说明)。

### 参数说明

| 参数 | 可选/必选 | 说明 |
|---|---|---|
| `command` | 必选，四选一 | `on`开启采集，`off`关闭采集，`restart`重启采集并重新加载配置，`status`查看采集状态和进程信息 |
| `--shm-prefix PREFIX` | 可选 | 指定共享内存和信号量的名称前缀，覆盖环境变量`MS_SERVICE_METRIC_SHM_PREFIX` |
| `--max-procs N` | 可选 | 指定最大进程数，覆盖环境变量`MS_SERVICE_METRIC_MAX_PROCS` |
| `-h`、`--help` | 可选 | 显示帮助信息并退出，无需指定命令 |

### 使用示例

按以下顺序操作即可完成指标监测的完整流程：

1. **设置环境变量并启动服务（含Prometheus多进程模式）**
2. **开启采集**
3. **发送推理请求**
4. **查看指标（访问指标接口或接入Grafana）**

#### 步骤1：设置环境变量并启动服务（含Prometheus多进程模式）

在启动推理服务前，按需设置以下环境变量。

| 环境变量 | 说明 |
|----------|------|
| `PROMETHEUS_MULTIPROC_DIR` | 必填。Prometheus多进程指标目录，每次启动使用新目录，避免混入历史样本 |
| `MS_SERVICE_METRIC_CONFIG_PATH` | 可选。指定本地YAML文件或目录，新增点位时使用 |
| `MS_SERVICE_METRIC_VLLM_CONFIG` | 可选。指定vLLM适配器使用的配置文件，默认使用随包配置 |

以下示例使用默认配置。将`/path/to/model`替换为本地模型路径。若需采集Worker初始化时的显存快照，请在执行`vllm serve`前先执行`ms-service-metric on`。

```bash
export PROMETHEUS_MULTIPROC_DIR="$(mktemp -d)"
vllm serve /path/to/model --served-model-name demo --port 8000
```

如需新增点位，请先按[自定义Hook点位](#自定义hook点位)准备YAML并指定路径。使用`--port`修改服务端口时，请同步修改后续命令中的端口。

#### 步骤2：开启采集

服务就绪后，在同一环境另开终端。若已提前开启采集，只需检查状态。

```bash
ms-service-metric on
ms-service-metric status
```

确认`State`为`ON`后再发送请求。采集结束后，执行`ms-service-metric off`关闭采集。

#### 步骤3：发送推理请求

向服务发送一次推理请求。地址、端口和模型名需与启动参数一致。

```bash
curl -fsS http://localhost:8000/v1/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"demo","prompt":"Beijing is a","max_tokens":5,"temperature":0}'
```

#### 步骤4：查看指标（访问指标接口或接入Grafana）

查询同一服务的Prometheus接口。出现以`vllm_profiling_`开头的样本，表示插件已上报数据。

```bash
curl -fsS http://localhost:8000/metrics | grep '^vllm_profiling_'
```

如需可视化，在Prometheus中添加采集目标`<vLLM 服务地址>:8000`，抓取路径设为`/metrics`。在Grafana中添加Prometheus数据源，选择 **Dashboards > Import**，导入 [Dashboard样例文件](./example/MsServiceMetric-grafana-Dashboard.json) 并选择该数据源。

如需根据采集结果排查请求时延升高、KVCache不足等问题，请参见[指标分析方法](#指标分析方法)。

### 输出说明

推理请求完成后，可通过vLLM服务的`/metrics`接口查看以`vllm_profiling_`开头的调度、资源使用和执行耗时等指标，详见[结果说明](#结果说明)。

## 结果说明

### 结果示例

以默认配置中的`engine_core_outputs_len`为例，查询每批输出条数的采样次数和累计值。

```bash
curl -fsS http://localhost:8000/metrics | grep -E '^vllm_profiling_engine_core_outputs_len_(count|sum)'
```

```text
vllm_profiling_engine_core_outputs_len_count{dp="0",phase="mixed",role="mixed"} 2.0
vllm_profiling_engine_core_outputs_len_sum{dp="0",phase="mixed",role="mixed"} 6.0
```

以上样本表示目标方法共调用2次，累计处理6条输出。

### 内置指标点位说明

以下按本仓适配器、[vLLM da61df2](https://github.com/vllm-project/vllm/tree/da61df22d822ac5e9fd3acbf068bcbf783ecacee/vllm/v1) 和 [vLLM Ascend d04d517](https://github.com/vllm-project/vllm-ascend/tree/d04d517f023a71f3ce417f4d9b3aa85cbfd30e94/vllm_ascend/observability/ms_metrics) 的源码整理。表中列出源码中可定位到采集路径的指标，实际样本取决于安装版本、执行路径和采集级别。vLLM原生的`vllm:`指标另行统计。

- 查询时在表中名称前加`vllm_profiling_`。Counter未以`_total`结尾时需补上该后缀。Histogram查询`_bucket`、`_sum`或`_count`。
- `dp`、`role`和`phase`为公共标签。表中列出额外标签或需要关注的维度。只看到`# HELP`、`# TYPE`时，还不能确认已采到样本。
- vLLM-Ascend的`metrics.level`默认为`basic`。表中标为“仅`detail`”的指标需要开启详细采集。该设置只影响通过Ascend `handlers.common`记录的指标。

#### 调度与批处理类

`batch_size`、`waiting_batch_size`和`num_spec_tokens`来自`StatLoggerManager.record`收到的调度统计。最后一项仅在存在投机推理统计时记录。以`scheduler:`开头的指标需要运行对应调度方法。

`scheduler:ascend_preempt_outcome_total`由通用Handler记录，跟随`ms-service-metric`开关。三个抢占处理方法共用一个指标，用`reason`区分`recompute`、`aborted`和`lb_pause`。

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| batch_size | Histogram | engine | 当前正在执行的请求数量 |
| waiting_batch_size | Histogram | engine | 调度统计中的num_waiting_reqs，不含单独统计的延后请求 |
| num_spec_tokens | Histogram | engine | 投机推理配置的每步推测Token数，不代表实际接受量 |
| scheduler:duration | Histogram | - | 单次调度耗时 |
| scheduler:batch_size | Histogram | - | 单次调度输出的请求数量 |
| scheduler:running_queue_size | Histogram | - | 调度后running队列中的请求数量 |
| scheduler:seqlen:avg | Gauge | - | 单次调度批次内平均序列长度 |
| scheduler:seqlen:sum | Gauge | - | 单次调度批次内序列长度总和 |
| scheduler:phase_batch_size | Histogram | req_phase | 各请求阶段的调度请求数量 |
| scheduler:phase_scheduled_tokens | Histogram | req_phase | 各请求阶段的单次调度token数量 |
| scheduler:phase_scheduled_token_counter | Counter | req_phase | 各请求阶段累计调度token数量 |
| running_phase_batch_size | Histogram | req_phase | running队列中各请求阶段的请求数量 |
| waiting_phase_batch_size | Histogram | req_phase | waiting队列中各请求阶段的请求数量 |
| scheduler:add_request:duration | Histogram | - | 请求加入waiting队列的耗时 |
| scheduler:update_from_output:duration | Histogram | phase | Scheduler处理模型输出并更新状态的耗时 |
| scheduler:recompute_events | Counter | - | Scheduler._preempt_request正常返回次数 |
| scheduler:ascend_preempt_outcome_total | Counter | reason | 对应抢占处理方法正常返回的次数 |
| async_scheduling:seq_lens_update_ms | Histogram | - | CPU序列长度更新耗时（毫秒，仅`detail`） |
| async_scheduling:d2h_sync_ms | Histogram | - | 从设备同步到主机的阻塞时间（毫秒），跳过同步时无样本（仅`detail`） |

#### Token与慢请求类

采集依赖vLLM的迭代统计。关闭统计后部分指标可能没有样本。`input`和`output`按迭代记录，不能直接当作单个请求的长度。

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| total_tokens | Histogram | engine | 单次迭代中prompt token与generation token之和 |
| input | Histogram | engine | 单次迭代的输入Token数 |
| output | Histogram | engine | 单次迭代的生成Token数 |
| second_token_latency | Histogram | - | 第二个token的生成延迟 |
| fine_grained_ttft | Histogram | engine | 细粒度首token延迟（TTFT） |
| fine_grained_tpot | Histogram | engine | 已完成请求的平均输出Token耗时（TPOT） |
| decode_over_1s_count | Counter | - | Decode阶段单token间隔超过1s的累计次数 |
| prefill_over_threshold_count | Counter | threshold | Prefill首token延迟超过5s、10s、20s阈值的累计次数 |

#### KVCache与显存类

KVCache总块数、空闲块数和已分配块数由EngineCore进程在调用`Scheduler.make_stats`时从`kv_cache_manager.block_pool`读取，固定使用`phase="all"`，不受Ascend的`metrics.level`控制。缺少样本时，先检查该进程是否加载Hook、是否执行调度，以及是否与API服务共用同一多进程目录。

`engine:memory:*`是`NPUWorker.compile_or_warm_up_model`返回时的显存快照。要采集这些指标，需在Worker初始化前开启采集。

不同KV连接器的统计位置可能在调度器或Worker，跨TP rank汇总前请确认是否重复计数。

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| total_kvcache_blocks | Gauge | - | 当前DP域KVCache block总数 |
| free_kvcache_blocks | Gauge | - | 当前DP域KVCache空闲block数 |
| allocated_kvcache_blocks | Gauge | - | 总块数减空闲块数，再减去1个保留块 |
| block_allocate_failures | Counter | - | KVCache block分配失败次数 |
| engine:memory:total_gb | Gauge | - | NPUWorker初始化时设备总显存，单位GiB |
| engine:memory:utilization_ratio | Gauge | - | vLLM配置的显存使用比例 |
| engine:memory:reserved_gb | Gauge | - | vLLM按显存使用比例预留的显存，单位GiB |
| engine:memory:weights_gb | Gauge | - | 模型权重占用显存，单位GiB |
| engine:memory:kvcache_gb | Gauge | - | 可用于KVCache的显存，单位GiB |
| engine:memory:non_torch_gb | Gauge | - | 非PyTorch组件占用显存，单位GiB |
| engine:memory:activation_gb | Gauge | - | Profile过程中峰值activation显存，单位GiB |
| engine:memory:graph_gb | Gauge | - | NPU Graph占用显存，单位GiB |
| kv:xfer_finished_total | Counter | connector | 已结束的远端接收数，可包含失败项 |
| kv:xfer_failed_total | Counter | connector | 调度器收到的失败接收数 |
| kv:invalid_blocks_total | Counter | connector | 连接器报告的无效块数 |
| kv:remote_kv_waiting_requests | Gauge | connector | 等待远端KV的请求数 |
| kvpool:put_failure_keys_total | Counter | backend | KV Pool写入失败的键数 |
| kvpool:load_error_blocks_total | Counter | mode | KV Pool加载出错的块数 |
| kvpool:layerwise_load_get_duration_ms | Histogram | mode | 逐层加载耗时，含流水线等待（毫秒，仅`detail`） |

#### 引擎与端到端耗时类

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| engine:async_add_request:duration | Histogram | - | AsyncLLM添加请求的耗时 |
| engine:generate:duration | Histogram | - | AsyncLLM.generate调用耗时。异步生成器返回后仍需迭代，不能代表流式请求端到端耗时 |
| engine:tokenizer_encode | Histogram | - | InputProcessor.process_inputs耗时，包含输入处理 |
| async_llm:record_stats:duration | Histogram | phase | StatLoggerManager.record耗时 |
| async_llm:abort_requests:duration | Histogram | phase | AsyncLLM中止请求的耗时 |
| output_processor_duration | Histogram | phase | OutputProcessor处理输出的耗时 |
| engine_core_outputs_len | Histogram | phase | OutputProcessor单次处理的engine core输出数量 |
| engine_core:process_input_queue:duration | Histogram | phase | EngineCore处理输入队列的耗时 |
| engine_core:process_engine_step:duration | Histogram | phase | EngineCore处理engine step的耗时 |
| engine_core:engine_core_step:duration | Histogram | phase | EngineCore.step耗时，不含step_with_batch_queue路径 |

#### 执行器与NPU阶段耗时类

`MultiprocExecutor`指标只在多进程执行器路径采集。Ascend V2的`execute_model`和`prepare_inputs`由框架Provider配置，方法在`vllm_ascend.worker.v2.model_runner.NPUModelRunner`下。

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| executor:execute_model:duration | Histogram | phase | MultiprocExecutor执行模型的耗时 |
| executor:model_runner_execute_model:duration | Histogram | phase | NPUModelRunner.execute_model执行耗时 |
| executor:prepare_inputs:duration | Histogram | phase | NPUModelRunner准备输入的耗时 |
| executor:sample_tokens:duration | Histogram | phase | MultiprocExecutor.sample_tokens采样耗时 |
| record_function_or_nullcontext | Histogram | name、phase、role | vLLM/vLLM-Ascend内部record function片段耗时 |
| lifecycle:sleep:duration_ms | Histogram | level | Worker休眠耗时（毫秒） |
| lifecycle:wake:duration_ms | Histogram | tags | Worker唤醒耗时（毫秒） |
| executor:sample_tokens:duration_ms | Histogram | runner | V2 NPUModelRunner采样耗时（毫秒），执行器同名无 _ms后缀的指标以秒为单位（仅`detail`） |
| parallel:moe_comm_selection_total | Counter | comm | MoE通信方式选择次数（仅`detail`） |

#### 异常状态类

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| running_to_waiting_count | Counter | - | Scheduler._preempt_request正常返回次数，与scheduler:recompute_events同时累加 |
| request_prefill_pending_nums | Counter | - | running队列满且waiting/skipped_waiting中仍有请求时的pending累计次数 |
| rpc_errors | Counter | exception_type | MultiprocExecutor.collective_rpc异常次数 |
| health_check_failed | Counter | - | `/health`检查失败、返回503或EngineDeadError的次数 |
| runtime_guard:anomaly:count | Counter | incident_type | Runtime Guard处理的异常告警次数 |

#### EPLB类

EPLB负载指标只在启用均衡度日志、执行负载同步且有非零负载时由EP rank 0上报。迁移指标依赖HIXL通信路径。

| 指标名称 | 类型 | 标签 | 说明 |
|----------|------|------|------|
| eplb:expert_load:avg_tokens | Gauge | rank、model | 各层EP rank平均Token数之和 |
| eplb:expert_load:max_tokens | Gauge | rank、model | 各层EP rank最大Token数之和 |
| eplb:expert_load:balancedness | Gauge | rank、model | 平均负载与最大负载之比 |
| eplb:transfer:send_experts | Gauge | rank、phase、layer | 发送的专家数量 |
| eplb:transfer:recv_experts | Gauge | rank、phase、layer | 接收的专家数量 |
| eplb:transfer:comm_requests | Gauge | rank、phase、layer | 专家迁移涉及的不同对端rank数 |
| eplb:transfer:est_bytes | Gauge | rank、phase、layer | 专家迁移估算字节数 |

## 扩展功能

### 自定义Hook点位

当现有指标无法满足性能分析需求时，可以在YAML中新增Hook点位，指定要监测的函数和采集的指标。框架在函数调用时自动记录数据，无需修改函数源码。

#### 注意事项

- 本地使用时，YAML文件可放在任意目录。启动前将`MS_SERVICE_METRIC_CONFIG_PATH`设为文件路径或所在目录。指定目录时只加载第一层的`.yaml`和`.yml`文件。
- 随vLLM Ascend发布时，在`vllm_ascend/observability/ms_metrics/config/`下修改或新建对应模块的YAML。目标函数须属于`vllm_ascend.*`。
- 本地配置会覆盖同一`symbol`的全部原有配置。要保留原指标，请将原条目一并复制到本地YAML。
- 修改YAML后执行`ms-service-metric restart`。修改环境变量或Python代码后重启vLLM。

#### 配置字段说明

| 字段 | 说明 | 示例 |
|------|------|------|
| `symbol` | 必填。格式为`模块路径:类名.方法名`或`模块路径:函数名` | `vllm.v1.engine.output_processor:OutputProcessor.process_outputs` |
| `min_version` | 可选。最低框架版本，含该版本 | `"0.9.1"` |
| `max_version` | 可选。最高框架版本，含该版本 | `"0.11.0"` |
| `handler` | 可选。指定采集逻辑，省略时使用默认Handler | `custom_handler:collect` |
| `metrics` | 默认Handler必填。列出此点位要采集的指标 | 见下方示例 |
| `metrics[].name` | 指标名，须符合《[Prometheus命名规范](https://prometheus.io/docs/practices/naming/)》。工具自动添加`vllm_profiling_`前缀 | `custom:engine_core_outputs_per_call` |
| `metrics[].type` | `timer`（默认）记录耗时，`counter`累加，`gauge`记录最新值，`histogram`统计分布 | `histogram` |
| `metrics[].expr` | 指标值表达式。`timer`自动计时，其他类型省略时取1 | `len(engine_core_outputs)` |
| `metrics[].buckets` | 可选。按递增顺序填写直方图分桶上界 | `[0, 1, 10, 100, 1000]` |
| `metrics[].labels` | 可选。每个标签填写名称和取值表达式 | `[{name: stage, expr: "'output'"}]` |

`expr`中可用`duration`获取耗时（秒）、`ret`获取返回值、`self.属性名`获取实例属性，也可直接使用形参名和函数返回时已赋值的局部变量名。支持算术和`len()`等函数，不支持比较和三元表达式。

#### 配置示例

**1. 找到目标函数**

先确定何时采样，再从当前版本的源码中找到对应函数，确认能从哪里取值。

例如，要统计每批输出的条数，可选择vLLM的`OutputProcessor.process_outputs`。它的参数`engine_core_outputs`是本批输出列表，取列表长度即可。

**2. 在YAML中添加点位**

将以下条目写入YAML文件。这里以当前目录下的`hooks.yaml`为例。

```yaml
- symbol: "vllm.v1.engine.output_processor:OutputProcessor.process_outputs"  # 目标方法的完整路径
  metrics:
    - name: custom:engine_core_outputs_per_call  # 指标名，vLLM 会自动添加前缀
      type: histogram  # 统计每批输出条数的分布
      expr: "len(engine_core_outputs)"  # 计算当前批次的输出条数
      buckets: [0, 1, 10, 100, 1000]  # 分桶上界
```

**3. 判断是否需要指定Handler**

**使用默认Handler。** 只需计时、计次或用`expr`取值时，省略`handler`，无需编写Python代码。本例用`len(engine_core_outputs)`即可得到每批输出的条数。

**复用已有Handler。** 让新函数沿用已有的采集逻辑，只需修改YAML。下面以 [v1_metrics.yaml](./ms_service_metric/adapters/vllm/config/v1_metrics.yaml) 中的两组点位为例。

**示例一：沿用计时方式，换一个指标名。** `AsyncLLM.add_request`用`phase_all_handler`统计耗时，不区分推理阶段。要用同样的方式统计`InputProcessor.process_inputs`的耗时，复制原条目，保留`handler`，修改`symbol`和`metrics`下的`name`。

```yaml
- symbol: vllm.v1.engine.input_processor:InputProcessor.process_inputs  # 改成目标方法
  handler: ms_service_metric.adapters.vllm.handlers.metric_handlers:phase_all_handler  # 原样保留
  metrics:
    - name: engine:tokenizer_encode  # 改成新指标名
```

**示例二：沿用整组调度指标。** `Scheduler.schedule`使用的`scheduler_scheduler_hooker`已经记录调度耗时、批大小等指标。要让`RecomputeScheduler.schedule`上报同一组指标，复制原条目，只改`symbol`，无需填写`metrics`。

```yaml
- symbol: vllm_ascend.core.recompute_scheduler:RecomputeScheduler.schedule  # 只改这一行
  handler: ms_service_metric.adapters.vllm.handlers.metric_handlers:scheduler_scheduler_hooker
```

复用前确认新方法能提供Handler读取的数据。示例二要求调度器有`running`队列，返回值中有`num_scheduled_tokens`等字段。

**编写自定义Handler。** 如果默认和已有Handler都无法满足需求，例如需要比较调用前后的状态，可按以下步骤实现。

- 在本地YAML所在目录新建`custom_handler.py`，定义`def collect(original_func, *args, **kwargs)`。
- 调用一次`result = original_func(*args, **kwargs)`，按需在调用前后取值。包装协程时使用`async def`和`await`。
- 通过`ms_service_metric.provider_api.get_metric_recorder()`获取记录器，调用`get_or_create_metric(name, metric_type=...)`注册指标，再用`record_metric(name, value)`记录数值，最后返回`result`。
- 在`symbol`同级填写`handler: "custom_handler:collect"`，省略`metrics`。

随vLLM Ascend发布时，在`vllm_ascend/observability/ms_metrics/handlers/`下实现函数，在`handlers/__init__.py`中导出，再用`handler: "vllm_ascend.observability.ms_metrics.handlers:函数名"`引用。

如需在Python中读取原函数的局部变量，将`collect`写成生成器`def collect(ctx)`。只写一次`yield`，由框架调用原函数。随后通过`ctx.return_value`和`ctx.local_values`读取返回值和局部变量。

**4. 验证新增点位是否生效**

启动服务前指定配置文件，再按[使用示例](#使用示例)启动服务并开启采集。

```bash
export MS_SERVICE_METRIC_CONFIG_PATH="$PWD/hooks.yaml"
```

在发送推理请求前后各执行一次以下命令。

```bash
curl -fsS http://localhost:8000/metrics | grep -E '^vllm_profiling_custom:engine_core_outputs_per_call_(count|sum)'
```

对比同一组标签的样本。`_count`增大表示点位已触发，`_sum`的增量应等于测试期间处理的输出总条数。首次查询无样本时按0计。

## 指标分析方法

### 分析顺序

按业务时延、调度与容量、模型执行、异常状态的顺序排查。

1. 使用`fine_grained_ttft`和`fine_grained_tpot`区分首Token和后续Token延迟，端到端时延以压测客户端记录为准。
2. 使用`waiting_batch_size`、`batch_size`和`scheduler:duration`判断请求是否阻塞在调度阶段。
3. 使用`free_kvcache_blocks`、`allocated_kvcache_blocks`、`block_allocate_failures`、`running_to_waiting_count`判断KVCache是否限制请求进入执行阶段。
4. 使用`executor:execute_model:duration`和`executor:model_runner_execute_model:duration`判断模型执行是否变慢。
5. 使用`output_processor_duration`、`rpc_errors`和`health_check_failed`排查输出处理和异常路径。
6. 按`instance`、`dp`、`phase`、`rank`拆分结果，区分全局问题与局部热点。

对比时使用相同模型、版本、输入/输出Token分布、并发和服务参数。异常判断以同负载正常窗口为基线，连续采集点形成的趋势才作为诊断证据。

### 按指标类型查询

| 类型 | 正确用法 | 说明 |
|---|---|---|
| Gauge | 直接查看当前值、范围和实例差异 | 适用于KVCache Block、显存等状态量 |
| Counter | 使用`rate()`查看速率，使用`increase()`查看窗口增量 | 进程重启会使Counter归零 |
| Histogram | 使用`_bucket`计算分位数，使用`_sum/_count`计算平均值 | 计算分位数时必须保留`le`标签 |

在Prometheus中执行以下查询，按抓取间隔和压测时长调整时间窗口。`instance`通常由Prometheus抓取时添加。投机推理接受率使用vLLM原生指标。

**调度耗时P99**

```promql
histogram_quantile(
  0.99,
  sum by (le, instance, dp) (
    rate(vllm_profiling_scheduler:duration_bucket[5m])
  )
)
```

**模型执行平均耗时**

```promql
sum by (instance, dp, phase) (
  rate(vllm_profiling_executor:execute_model:duration_sum[5m])
)
/
sum by (instance, dp, phase) (
  rate(vllm_profiling_executor:execute_model:duration_count[5m])
)
```

**KVCache使用率（%，扣除1个保留块，要求总块数大于1）**

```promql
100 * (
  1 -
  vllm_profiling_free_kvcache_blocks
  /
  (vllm_profiling_total_kvcache_blocks - 1)
)
```

**KVCache分配失败增量**

```promql
sum by (instance, dp) (
  increase(vllm_profiling_block_allocate_failures_total[5m])
)
```

**调度重计算增量**

```promql
sum by (instance, dp) (
  increase(vllm_profiling_scheduler:recompute_events_total[5m])
)
```

**投机推理接受率**

```promql
sum by (instance, role) (
  rate(vllm:spec_decode_num_accepted_tokens_total[5m])
)
/
clamp_min(
  sum by (instance, role) (
    rate(vllm:spec_decode_num_draft_tokens_total[5m])
  ),
  1e-9
)
```

投机推理接受率使用vLLM原生Counter，含义为窗口内被接受的草稿Token数除以草稿Token总数。保留实例维度，分母没有增量的窗口不参与比较。

### 指标组合与定界结论

| 指标组合 | 优先排查方向 | Tracing检查项 |
|---|---|---|
| TTFT升高，waiting升高，模型执行耗时稳定 | 耗时增加在模型执行之前 | 调度Span、调度到模型执行之间的空白 |
| waiting升高，scheduler P99升高，NPU利用率低，model耗时稳定 | 调度或Host路径形成瓶颈 | `vllm.scheduler.schedule`与model Span的差值 |
| free blocks持续低位，分配失败增加，waiting与TTFT同步升高 | KVCache容量限制请求调度 | 请求关联、调度后等待区间、相同Token规模的对照Trace |
| 投机推理接受率下降，TPOT或输出Token吞吐劣化，草稿Token规模稳定 | 草稿Token有效产出下降 | Tracing仅用于排除调度、执行和输出阶段，接受率由Counter或Profiler确认 |
| TPOT升高，execute model与model runner同步升高，scheduler稳定 | 模型执行阶段变慢 | `vllm.model.execute`、`vllm_ascend.model_runner.execute` |
| execute model升高，model runner稳定 | Executor外围开销增加 | IPC、同步、数据准备和Span间空白 |
| output processor升高，model稳定 | 输出处理阶段变慢 | `vllm.output.process` |
| 只有部分dp/rank异常 | 局部负载或资源不均 | 对比异常与正常dp/rank的请求和Token规模 |

排查时，在同一时间窗口交叉检查业务时延、阶段耗时和资源容量，避免仅凭单个指标判断根因。

### 可选：从Metrics下钻到Tracing

需要定位到具体请求时，可结合Tracing查看调用路径。

1. 在Grafana中记录异常开始时间、结束时间、实例、DP域和请求阶段。
2. 在Jaeger中选择覆盖该时间窗口的Lookback，限定相同服务。
3. 选择相同Token规模和请求阶段的正常、异常观测组。
4. 使用`request.id`、`request.ids`、Trace ID和Span Links确认请求与Batch的关联。
5. 对比scheduler、model、model runner和output Span，只有同一Trace ID或统一Perfetto Timeline才计算Span间空白。

## 相关文档

- 《[vLLM服务化性能采集工具](../docs/zh/user_guide/vLLM_service_oriented_performance_collection_tool.md)》：性能剖析与Trace分析
- 《[vLLM Hook Tracing使用指南](../docs/zh/user_guide/vLLM_hook_tracing_instruct.md)》：请求链路分析
- 《[vLLM-Ascend可观测性性能诊断指南](../docs/zh/best_practices/vllm_ascend_observability_analysis_guide.md)》：Metrics与Tracing联合分析
- 《[数据采集配置说明](../docs/zh/user_guide/msserviceprofiler_serving_tuning_instruct.md)》：`ms_service_profiler_config.json`配置详解
