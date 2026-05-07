# 拆分评价单元 - 路径输入版本

import arcpy
import os
from arcpy.sa import RemapRange

# ============ 路径配置 ============
# 请在此处修改路径

first_unit = r"D:\大二下\local\土特产\mission_2026_3_9\04过程数据\土特产评价单元\02拆分工具箱测试.gdb\四会市初步评价单元"  # 初始评价单元
county_name = "四会市"  # 用于生成中间结果名称
qinshi_raster = r"D:\大二下\local\土特产\mission_2026_3_9\04过程数据\土特产评价单元\02拆分重构.gdb\坡度"  # 主导限制因素原始栅格
remap = RemapRange([[0, 2, 1], [2, 6, 2], [6, 15, 3], [15, 25, 4], [25, 90, 5]])  # 重分类映射表
sanpu_toolbox = r"D:\三普工具箱1110-1.atbx"  # 三普工具箱
output_unit = r"D:\大二下\local\土特产\mission_2026_3_9\04过程数据\土特产评价单元\02拆分重构.gdb\重构测试"  # 最终输出路径

# 中间结果存放目录（使用独立临时地理数据库，程序结束时删除）
temp_gdb = os.path.join(os.path.dirname(os.path.dirname(first_unit)), f"{county_name}_temp.gdb")  # 临时GDB

def cleanup_temp():
    """删除所有临时要素和临时GDB"""
    if arcpy.Exists(temp_gdb):
        arcpy.management.Delete(temp_gdb)

# ============ 工具执行 ============
if __name__ == '__main__':
    arcpy.AddMessage("清理旧临时数据...")
    cleanup_temp()
    # 创建临时GDB
    arcpy.management.CreateFileGDB(os.path.dirname(temp_gdb), os.path.basename(temp_gdb))
    # 清理上一次的输出结果
    if arcpy.Exists(output_unit):
        arcpy.management.Delete(output_unit)

    # 获取目标坐标系（first_unit 的坐标系）
    desc_first = arcpy.Describe(first_unit)
    target_sr = desc_first.spatialReference
    arcpy.AddMessage(f"目标坐标系: {target_sr.name}")

    arcpy.AddMessage("载入三普工具箱")
    arcpy.ImportToolbox(sanpu_toolbox)

    def to_temp(name):
        """生成中间结果路径（直接使用独立的临时GDB）"""
        short_names = {
            "栅格_坐标转换": "r_prj",
            "重分类": "r_rc",
            "滤波1": "r_f1",
            "滤波2": "r_f2",
            "边界清理1": "r_bc1",
            "边界清理2": "r_bc2",
            "栅格转面": "r_r2p",
            "循环消除": "r_el",
            "平滑面": "r_sm",
            "分级点": "r_pt",
            "单元最值": "r_mm",
            "拆分目标": "r_sp",
            "不拆分目标": "r_nsp",
            "目标分割线": "r_cl",
            "分级线": "r_sl",
            "拆分结果": "r_sr",
            "合并结果": "r_mg",
            "未消除单元结果": "r_pe",
            "Eliminate预消除": "r_ep",
            "最终输出_坐标转换": "r_pf"
        }
        short_name = short_names.get(name, name[:8])
        return os.path.join(temp_gdb, short_name)

    # 检查栅格坐标系，如果与目标不同则转换
    desc_raster = arcpy.Describe(qinshi_raster)
    raster_sr = desc_raster.spatialReference
    if raster_sr.name != target_sr.name:
        arcpy.AddMessage(f"栅格坐标系({raster_sr.name})与目标坐标系({target_sr.name})不同，需要转换")
        qinshi_raster_temp = to_temp("栅格_坐标转换")
        arcpy.management.ProjectRaster(
            in_raster=qinshi_raster,
            out_raster=qinshi_raster_temp,
            out_coor_system=target_sr,
            resampling_type="NEAREST"
        )
        qinshi_raster = qinshi_raster_temp
        arcpy.AddMessage("栅格坐标系转换完成")
    else:
        arcpy.AddMessage("栅格坐标系与目标坐标系一致，无需转换")

    arcpy.AddMessage("重分类")
    reclassified_qinshi = to_temp("重分类")
    out_reclass = arcpy.sa.Reclassify(
        in_raster=qinshi_raster,
        reclass_field="VALUE",
        remap=remap
    )
    out_reclass.save(reclassified_qinshi)

    arcpy.AddMessage("平滑滤波1")
    filter_qinshi1 = to_temp("滤波1")
    filter_qinshi1_out_raster = arcpy.sa.MajorityFilter(
        in_raster=reclassified_qinshi,
        number_neighbors="EIGHT",
        majority_definition="MAJORITY"
    )
    filter_qinshi1_out_raster.save(filter_qinshi1)

    arcpy.AddMessage("平滑滤波2")
    filter_qinshi2 = to_temp("滤波2")
    filter_qinshi2_out_raster = arcpy.sa.MajorityFilter(
        in_raster=filter_qinshi1,
        number_neighbors="EIGHT",
        majority_definition="MAJORITY"
    )
    filter_qinshi2_out_raster.save(filter_qinshi2)

    arcpy.AddMessage("边界清理1")
    boundary_clean1 = to_temp("边界清理1")
    boundary_clean1_out_raster = arcpy.sa.BoundaryClean(
        in_raster=filter_qinshi2,
        sort_type="NO_SORT",
        number_of_runs="TWO_WAY"
    )
    boundary_clean1_out_raster.save(boundary_clean1)

    arcpy.AddMessage("边界清理2")
    boundary_clean2 = to_temp("边界清理2")
    boundary_clean2_out_raster = arcpy.sa.BoundaryClean(
        in_raster=boundary_clean1,
        sort_type="NO_SORT",
        number_of_runs="TWO_WAY"
    )
    boundary_clean2_out_raster.save(boundary_clean2)

    arcpy.AddMessage("栅格转面")
    qinshi_raster_to_polygon = to_temp("栅格转面")
    if arcpy.Exists(qinshi_raster_to_polygon):
        arcpy.management.Delete(qinshi_raster_to_polygon)
    arcpy.conversion.RasterToPolygon(
        in_raster=boundary_clean2,
        out_polygon_features=qinshi_raster_to_polygon,
        simplify="NO_SIMPLIFY",
        raster_field="Value",
        create_multipart_features="SINGLE_OUTER_PART"
    )
    arcpy.AddMessage(f"  栅格转面后要素数量: {int(arcpy.GetCount_management(qinshi_raster_to_polygon)[0])}")

    arcpy.AddMessage("小面积图斑消除（取代循环消除）")
    qinshi_eliminate = to_temp("循环消除")
    if arcpy.Exists(qinshi_eliminate):
        arcpy.management.Delete(qinshi_eliminate)

    # 创建输出要素类（基于原要素类结构）
    arcpy.management.CreateFeatureclass(
        out_path=temp_gdb,
        out_name="r_el",
        geometry_type="POLYGON",
        template=qinshi_raster_to_polygon
    )

    # 先把所有要素复制到输出要素类
    arcpy.AddMessage("  复制要素到临时类...")
    arcpy.management.Append(qinshi_raster_to_polygon, qinshi_eliminate, "NO_TEST")

    # 迭代消除小面积图斑
    arcpy.AddMessage("  qinshi_eliminate要素数量: {}".format(int(arcpy.GetCount_management(qinshi_eliminate)[0])))
    arcpy.AddMessage("  开始迭代消除...")
    merge_count = 0
    prev_small_count = -1
    same_count_iterations = 0
    iteration = 0

    while iteration < 25:
        iteration += 1

        # 收集小面积和大面积要素的信息
        small_list = []
        large_list = []
        oid_field = arcpy.Describe(qinshi_eliminate).OIDFieldName

        with arcpy.da.SearchCursor(qinshi_eliminate, ["OID@", "SHAPE@AREA"]) as s_cur:
            for row in s_cur:
                oid, area = row
                if area < 50000:
                    small_list.append((oid, area))
                else:
                    large_list.append((oid, area))

        small_count = len(small_list)
        arcpy.AddMessage(f"  第 {iteration} 次迭代: 小面积图斑 {small_count} 个")

        # 检查是否连续2次小图斑数量相同
        if small_count == prev_small_count:
            same_count_iterations += 1
            if same_count_iterations >= 2:
                arcpy.AddMessage(f"    连续2次数量相同，删除剩余孤岛并退出")
                if small_list:
                    small_oids = [str(oid) for oid, _ in small_list]
                    lyr_del = "lyr_del孤岛"
                    arcpy.MakeFeatureLayer_management(qinshi_eliminate, lyr_del,
                        where_clause=f"{oid_field} IN ({','.join(small_oids)})")
                    arcpy.DeleteFeatures_management(lyr_del)
                    arcpy.Delete_management(lyr_del)
                break
        else:
            same_count_iterations = 0
        prev_small_count = small_count

        if small_count == 0:
            break

        # 大面积OID集合
        large_oid_set = set(oid for oid, _ in large_list)

        # 找到每个小图斑的邻居（使用Spatial Join）
        lyr_target = "lyr_target_sj"
        lyr_join = "lyr_join_sj"
        if arcpy.Exists(lyr_target): arcpy.Delete_management(lyr_target)
        if arcpy.Exists(lyr_join): arcpy.Delete_management(lyr_join)

        small_oids = [str(oid) for oid, _ in small_list]
        arcpy.MakeFeatureLayer_management(qinshi_eliminate, lyr_target,
            where_clause=f"{oid_field} IN ({','.join(small_oids)})")
        arcpy.MakeFeatureLayer_management(qinshi_eliminate, lyr_join)

        out_sj = r"memory\sj_adj"
        if arcpy.Exists(out_sj): arcpy.Delete_management(out_sj)
        arcpy.analysis.SpatialJoin(lyr_target, lyr_join, out_sj,
            join_operation="JOIN_ONE_TO_MANY", join_type="KEEP_ALL", match_option="INTERSECT")

        # 解析邻居关系，找面积最大的邻居
        adj_dict = {}  # small_oid -> (neighbor_oid, neighbor_area)
        out_desc = arcpy.Describe(out_sj)
        out_fields = [f.name for f in out_desc.fields]
        t_fid = next((f for f in out_fields if "TARGET" in f.upper() and ("FID" in f.upper() or "OID" in f.upper())), None)
        j_fid = next((f for f in out_fields if "JOIN" in f.upper() and ("FID" in f.upper() or "OID" in f.upper())), None)

        if t_fid and j_fid:
            with arcpy.da.SearchCursor(out_sj, [t_fid, j_fid, "SHAPE@AREA"]) as s_cur:
                for t_oid, j_oid, j_area in s_cur:
                    if t_oid != j_oid and j_oid not in large_oid_set:
                        continue
                    if t_oid not in adj_dict or j_area > adj_dict[t_oid][1]:
                        adj_dict[t_oid] = (j_oid, j_area)

        arcpy.Delete_management(lyr_target)
        arcpy.Delete_management(lyr_join)
        arcpy.Delete_management(out_sj)

        # 构建合并任务
        to_merge = {}  # large_oid -> [small_oid, ...]
        for small_oid, (neighbor_oid, _) in adj_dict.items():
            if neighbor_oid in to_merge:
                to_merge[neighbor_oid].append(small_oid)
            else:
                to_merge[neighbor_oid] = [small_oid]

        if not to_merge:
            arcpy.AddMessage(f"    无可合并的邻居")
            continue

        arcpy.AddMessage(f"    合并 {len(to_merge)} 组...")

        # 收集所有需要删除的OID
        all_delete_oids = set()
        for large_oid, small_oid_list in to_merge.items():
            all_delete_oids.add(large_oid)
            all_delete_oids.update(small_oid_list)

        # 一次性读取所有需要的数据到缓存
        out_fields = [f.name for f in arcpy.Describe(qinshi_eliminate).fields
            if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
        search_fields = ["OID@"] + out_fields + ["SHAPE@", "SHAPE@AREA"]

        data_cache = {}
        oid_str = ",".join(map(str, all_delete_oids))
        with arcpy.da.SearchCursor(qinshi_eliminate, search_fields,
            where_clause=f"{oid_field} IN ({oid_str})") as s_cur:
            for row in s_cur:
                oid = row[0]
                geom = row[-2]
                area = row[-1]
                attrs = list(row[1:-2])  # OID@之后，SHAPE@之前
                data_cache[oid] = {'attrs': attrs, 'geom': geom, 'area': area}

        # 执行所有删除
        lyr_del = "lyr_del_batch"
        arcpy.MakeFeatureLayer_management(qinshi_eliminate, lyr_del,
            where_clause=f"{oid_field} IN ({','.join(map(str, all_delete_oids))})")
        arcpy.DeleteFeatures_management(lyr_del)
        arcpy.Delete_management(lyr_del)

        # 批量写入合并后的要素
        with arcpy.da.InsertCursor(qinshi_eliminate, out_fields + ["SHAPE@"]) as i_cur:
            for large_oid, small_oid_list in to_merge.items():
                all_oids = [large_oid] + small_oid_list
                all_geoms = [data_cache[oid]['geom'] for oid in all_oids]
                best_attrs = data_cache[large_oid]['attrs']  # 大面积要素的属性

                # 合并几何
                merged_geom = all_geoms[0]
                for g in all_geoms[1:]:
                    merged_geom = merged_geom.union(g)

                i_cur.insertRow(best_attrs + [merged_geom])
                merge_count += 1

        arcpy.AddMessage(f"    本轮完成，累计合并 {merge_count} 组")

    arcpy.AddMessage(f"  小面积消除后要素数量: {int(arcpy.GetCount_management(qinshi_eliminate)[0])}")

    arcpy.AddMessage("平滑面")
    qinshi_smooth = to_temp("平滑面")
    if arcpy.Exists(qinshi_smooth):
        arcpy.management.Delete(qinshi_smooth)
    arcpy.cartography.SmoothPolygon(
        in_features=qinshi_eliminate,
        out_feature_class=qinshi_smooth,
        algorithm="PAEK",
        tolerance="500 Meters",
        error_option="RESOLVE_ERRORS"
    )
    arcpy.AddMessage(f"  平滑面后要素数量: {int(arcpy.GetCount_management(qinshi_smooth)[0])}")

    arcpy.AddMessage("栅格转点")
    qinshi_points = to_temp("分级点")
    arcpy.conversion.RasterToPoint(
        in_raster=boundary_clean2,
        out_point_features=qinshi_points,
        raster_field="Value"
    )

    arcpy.AddMessage("提取单元最大值最小值")
    qinshi_unit_maxmin = to_temp("单元最值")
    arcpy.analysis.SpatialJoin(
        target_features=first_unit,
        join_features=qinshi_points,
        out_feature_class=qinshi_unit_maxmin,
        join_operation="JOIN_ONE_TO_ONE",
        join_type="KEEP_ALL",
        field_mapping=rf'qmax "qmax" true true false 4 Long 0 0,Max,#,{qinshi_points},grid_code,-1,-1;qmin "qmin" true true false 4 Long 0 0,Min,#,{qinshi_points},grid_code,-1,-1',
        match_option="INTERSECT"
    )

    arcpy.AddMessage("计算评价单元极差")
    arcpy.management.CalculateField(
        in_table=qinshi_unit_maxmin,
        field="qdelta",
        expression="!qmax! - !qmin!",
        expression_type="PYTHON3",
        field_type="LONG"
    )

    arcpy.AddMessage("提取拆分目标")
    split_aim = to_temp("拆分目标")
    arcpy.analysis.Select(
        in_features=qinshi_unit_maxmin,
        out_feature_class=split_aim,
        where_clause="qdelta >= 3"
    )

    arcpy.AddMessage("提取不拆分目标")
    not_split_aim = to_temp("不拆分目标")
    arcpy.analysis.Select(
        in_features=qinshi_unit_maxmin,
        out_feature_class=not_split_aim,
        where_clause="qdelta < 3"
    )

    arcpy.AddMessage("获取指定区域的拆分分界线")
    target_split_line = to_temp("目标分割线")
    arcpy.analysis.Clip(
        in_features=qinshi_smooth,
        clip_features=split_aim,
        out_feature_class=target_split_line
    )

    arcpy.AddMessage("得到评价单元分割线")
    qinshi_border = to_temp("分级线")
    arcpy.management.FeatureToLine(
        in_features=f"{target_split_line};{split_aim}",
        out_feature_class=qinshi_border,
        attributes="NO_ATTRIBUTES"
    )

    arcpy.AddMessage("得到拆分结果")
    qinshi_split_res = to_temp("拆分结果")
    arcpy.management.FeatureToPolygon(
        in_features=qinshi_border,
        out_feature_class=qinshi_split_res,
        attributes="ATTRIBUTES"
    )
    arcpy.AddMessage(f"  拆分结果要素数量: {int(arcpy.GetCount_management(qinshi_split_res)[0])}")

    arcpy.AddMessage("合并拆分与未拆分单元")
    qinshi_merge_res = to_temp("合并结果")
    if arcpy.Exists(qinshi_merge_res):
        arcpy.management.Delete(qinshi_merge_res)
    arcpy.management.Merge(
        inputs=f"{qinshi_split_res};{not_split_aim}",
        output=qinshi_merge_res,
        field_mappings=None,
        add_source="NO_SOURCE_INFO",
        field_match_mode="AUTOMATIC"
    )
    arcpy.AddMessage(f"  合并后要素数量: {int(arcpy.GetCount_management(qinshi_merge_res)[0])}")

    arcpy.AddMessage("按原边界裁剪")
    qinshi_unit_res = to_temp("未消除单元结果")
    arcpy.analysis.Clip(
        in_features=qinshi_merge_res,
        clip_features=first_unit,
        out_feature_class=qinshi_unit_res
    )

    arcpy.AddMessage("小面积图斑消除（最终结果）")
    # 反转逻辑：所有操作在内存中进行，避免对output_unit的删除操作
    out_desc = arcpy.Describe(qinshi_unit_res)
    oid_field = out_desc.OIDFieldName

    # 获取字段列表（排除系统字段）
    out_fields = [f.name for f in out_desc.fields
        if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
    search_fields = ["OID@"] + out_fields + ["SHAPE@", "SHAPE@AREA"]

    # 一次性读取所有要素到内存
    arcpy.AddMessage("  读取所有要素到内存...")
    all_data = {}
    with arcpy.da.SearchCursor(qinshi_unit_res, search_fields) as s_cur:
        for row in s_cur:
            oid = row[0]
            geom = row[-2]
            area = row[-1]
            attrs = list(row[1:-2])
            all_data[oid] = {'attrs': attrs, 'geom': geom, 'area': area}

    arcpy.AddMessage(f"  共读取 {len(all_data)} 个要素")

    # 先进行一次Eliminate消除
    arcpy.AddMessage("  进行Eliminate消除...")
    qinshi_eliminate_first = to_temp("Eliminate预消除")
    if arcpy.Exists(qinshi_eliminate_first):
        arcpy.management.Delete(qinshi_eliminate_first)

    layer_for_eliminate = "layer_eliminate"
    arcpy.MakeFeatureLayer_management(
        in_features=qinshi_unit_res,
        out_layer=layer_for_eliminate
    )
    arcpy.management.SelectLayerByAttribute(
        in_layer_or_view=layer_for_eliminate,
        selection_type="NEW_SELECTION",
        where_clause="Shape_Area < 5000"
    )
    arcpy.management.Eliminate(
        in_features=layer_for_eliminate,
        out_feature_class=qinshi_eliminate_first,
        selection="AREA",
        ex_where_clause="",
        ex_features=None
    )
    arcpy.management.Delete(layer_for_eliminate)

    # 读取Eliminate后的数据
    arcpy.AddMessage("  读取Eliminate后要素...")
    all_data.clear()
    with arcpy.da.SearchCursor(qinshi_eliminate_first, search_fields) as s_cur:
        for row in s_cur:
            oid = row[0]
            geom = row[-2]
            area = row[-1]
            attrs = list(row[1:-2])
            all_data[oid] = {'attrs': attrs, 'geom': geom, 'area': area}
    arcpy.AddMessage("  Eliminate后共 {} 个要素".format(len(all_data)))
    arcpy.AddMessage("  开始迭代消除...")
    iteration = 0

    while iteration < 25:
        iteration += 1

        # 按面积分组
        small_list = [(oid, data['area']) for oid, data in all_data.items() if data['area'] < 5000]
        large_list = [(oid, data['area']) for oid, data in all_data.items() if data['area'] >= 5000]

        small_count = len(small_list)
        arcpy.AddMessage(f"  第 {iteration} 次迭代: 小面积图斑 {small_count} 个")

        if small_count == 0:
            break

        large_oid_set = set(oid for oid, _ in large_list)

        # 构建当前数据的临时要素类用于Spatial Join
        temp_current = r"memory/temp_current"
        if arcpy.Exists(temp_current):
            arcpy.Delete_management(temp_current)

        # 创建临时要素类（使用template保持字段结构一致）
        arcpy.CreateFeatureclass_management(
            out_path="memory",
            out_name="temp_current",
            geometry_type="POLYGON",
            template=qinshi_unit_res
        )

        # 获取临时要素类的实际字段（可能有Join_Count等自动添加的字段）
        temp_desc = arcpy.Describe(temp_current)
        temp_fields = [f.name for f in temp_desc.fields
            if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
        insert_fields = temp_fields + ["SHAPE@"]

        # 插入当前all_data中的所有要素
        with arcpy.da.InsertCursor(temp_current, insert_fields) as i_cur:
            for oid, data in all_data.items():
                attrs = []
                for f_name in temp_fields:
                    val = data['attrs'][out_fields.index(f_name)] if f_name in out_fields else None
                    attrs.append(val if val is not None else 0)
                i_cur.insertRow(attrs + [data['geom']])

        # 用Spatial Join找每个小图斑的邻居（基于当前数据）
        small_oids = [str(oid) for oid, _ in small_list]
        lyr_target = "lyr_target_final"
        lyr_join = "lyr_join_final"
        if arcpy.Exists(lyr_target): arcpy.Delete_management(lyr_target)
        if arcpy.Exists(lyr_join): arcpy.Delete_management(lyr_join)

        arcpy.MakeFeatureLayer_management(temp_current, lyr_target,
            where_clause=f"{oid_field} IN ({','.join(small_oids)})")
        arcpy.MakeFeatureLayer_management(temp_current, lyr_join)

        out_sj = r"memory/sj_final"
        if arcpy.Exists(out_sj): arcpy.Delete_management(out_sj)
        arcpy.analysis.SpatialJoin(lyr_target, lyr_join, out_sj,
            join_operation="JOIN_ONE_TO_MANY", join_type="KEEP_ALL", match_option="INTERSECT")

        # 解析邻居关系，找面积最大的邻居
        adj_dict = {}
        sj_desc = arcpy.Describe(out_sj)
        sj_fields = [f.name for f in sj_desc.fields]
        t_fid = next((f for f in sj_fields if "TARGET" in f.upper() and ("FID" in f.upper() or "OID" in f.upper())), None)
        j_fid = next((f for f in sj_fields if "JOIN" in f.upper() and ("FID" in f.upper() or "OID" in f.upper())), None)

        sj_row_count = 0
        matched_count = 0
        skipped_not_large = 0
        skipped_self = 0

        if t_fid and j_fid:
            with arcpy.da.SearchCursor(out_sj, [t_fid, j_fid, "SHAPE@AREA"]) as s_cur:
                for t_oid, j_oid, j_area in s_cur:
                    sj_row_count += 1
                    if t_oid == j_oid:
                        skipped_self += 1
                        continue
                    if j_oid not in large_oid_set:
                        skipped_not_large += 1
                        continue
                    matched_count += 1
                    if t_oid not in adj_dict or j_area > adj_dict[t_oid][1]:
                        adj_dict[t_oid] = (j_oid, j_area)

        arcpy.Delete_management(lyr_target)
        arcpy.Delete_management(lyr_join)
        arcpy.Delete_management(out_sj)
        arcpy.Delete_management(temp_current)

        # 构建合并任务
        to_merge = {}
        for small_oid, (neighbor_oid, _) in adj_dict.items():
            if neighbor_oid in to_merge:
                to_merge[neighbor_oid].append(small_oid)
            else:
                to_merge[neighbor_oid] = [small_oid]

        if not to_merge:
            arcpy.AddMessage("    无可合并的邻居，退出")
            break

        arcpy.AddMessage("    合并 {} 组...".format(len(to_merge)))

        # 在内存中执行合并
        merged_count = 0
        skip_no_large = 0
        skip_too_few = 0
        skip_no_geom = 0

        for large_oid, small_oid_list in to_merge.items():
            # 跳过已被删除的OID
            if large_oid not in all_data:
                skip_no_large += 1
                continue
            valid_oids = [large_oid] + [oid for oid in small_oid_list if oid in all_data]
            if len(valid_oids) < 2:
                skip_too_few += 1
                continue

            all_geoms = [all_data[oid]['geom'] for oid in valid_oids if all_data[oid]['geom'] is not None]
            if not all_geoms:
                skip_no_geom += 1
                continue

            all_geoms = [all_data[oid]['geom'] for oid in valid_oids if all_data[oid]['geom'] is not None]
            if not all_geoms:
                continue

            merged_geom = all_geoms[0]
            for g in all_geoms[1:]:
                merged_geom = merged_geom.union(g)

            best_attrs = all_data[large_oid]['attrs']
            all_data[large_oid]['geom'] = merged_geom
            all_data[large_oid]['attrs'] = best_attrs

            for oid in small_oid_list:
                if oid in all_data:
                    del all_data[oid]

            merged_count += 1

        arcpy.AddMessage("    本轮合并 {} 个图斑".format(merged_count))

        remaining_small = sum(1 for data in all_data.values() if data['area'] < 5000)
        if remaining_small == 0:
            break

    arcpy.AddMessage(f"  迭代完成，最终 {len(all_data)} 个图斑")

    # 如果迭代后仍有小面积图斑，直接删除
    remaining_small = sum(1 for data in all_data.values() if data['area'] < 5000)
    if remaining_small > 0:
        arcpy.AddMessage(f"  仍有 {remaining_small} 个小面积图斑，直接删除")
        to_delete = [oid for oid, data in all_data.items() if data['area'] < 5000]
        for oid in to_delete:
            del all_data[oid]

    # 一次性写入所有结果
    arcpy.AddMessage("  写入最终结果...")
    if arcpy.Exists(output_unit):
        arcpy.management.Delete(output_unit)
    arcpy.management.CreateFeatureclass(
        out_path=os.path.dirname(output_unit),
        out_name=os.path.basename(output_unit),
        geometry_type="POLYGON",
        template=qinshi_unit_res
    )
    # 手动指定坐标系（CreateFeatureclass不会从template复制空间参考）
    arcpy.management.DefineProjection(output_unit, target_sr)

    insert_fields = out_fields + ["SHAPE@"]
    with arcpy.da.InsertCursor(output_unit, insert_fields) as i_cur:
        for oid, data in all_data.items():
            attrs = [v if v is not None else 0 for v in data['attrs']]
            i_cur.insertRow(attrs + [data['geom']])

    arcpy.AddMessage(f"  最终输出要素数量: {int(arcpy.GetCount_management(output_unit)[0])}")

    # 检查最终输出坐标系，如果与目标不同则转换
    desc_output = arcpy.Describe(output_unit)
    output_sr = desc_output.spatialReference
    if output_sr.name != target_sr.name:
        arcpy.AddMessage(f"最终输出坐标系({output_sr.name})与目标坐标系({target_sr.name})不同，需要转换")
        output_unit_temp = to_temp("最终输出_坐标转换")
        arcpy.management.Project(
            in_dataset=output_unit,
            out_dataset=output_unit_temp,
            out_coor_system=target_sr
        )
        # 复制回 output_unit
        arcpy.management.CopyFeatures(output_unit_temp, output_unit)
        arcpy.AddMessage("最终输出坐标系转换完成")
    else:
        arcpy.AddMessage("最终输出坐标系与目标坐标系一致")

    arcpy.AddMessage("评价单元拆分完成")