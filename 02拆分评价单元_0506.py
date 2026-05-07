# 拆分评价单元 - 工具箱版本

import arcpy
import os
from arcpy.sa import RemapRange

if __name__ == '__main__':
    first_unit = arcpy.GetParameterAsText(0)
    county_name = arcpy.GetParameterAsText(1)
    qinshi_raster = arcpy.GetParameterAsText(2)
    remap_text = arcpy.GetParameterAsText(3)
    sanpu_toolbox = arcpy.GetParameterAsText(4)
    output_unit = arcpy.GetParameterAsText(5)

    # temp_gdb 基于 first_unit 位置，与 output_unit 无关
    temp_gdb = os.path.join(os.path.dirname(os.path.dirname(first_unit)), f"{county_name}_temp.gdb")

    def cleanup_temp():
        if arcpy.Exists(temp_gdb):
            arcpy.management.Delete(temp_gdb)

    arcpy.AddMessage("清理旧临时数据...")
    cleanup_temp()
    arcpy.management.CreateFileGDB(os.path.dirname(temp_gdb), os.path.basename(temp_gdb))

    if arcpy.Exists(output_unit):
        arcpy.management.Delete(output_unit)

    arcpy.AddMessage("first_unit: {}".format(first_unit))
    arcpy.AddMessage("first_unit要素数量: {}".format(int(arcpy.GetCount_management(first_unit)[0])))
    arcpy.AddMessage("output_unit: {}".format(output_unit))
    arcpy.AddMessage("temp_gdb: {}".format(temp_gdb))
    arcpy.AddMessage("qinshi_raster: {}".format(qinshi_raster))

    arcpy.AddMessage("remap_text: {}".format(remap_text))

    # 解析remap（支持逗号或空格分隔）
    remap_text = remap_text.replace(",", " ")
    remap_items = []
    for item in remap_text.split(";"):
        parts = item.split()
        if len(parts) >= 3:
            remap_items.append([float(parts[0]), float(parts[1]), int(parts[2])])
    remap = RemapRange(remap_items)

    # 获取目标坐标系
    desc_first = arcpy.Describe(first_unit)
    target_sr = desc_first.spatialReference
    arcpy.AddMessage("目标坐标系: {}".format(target_sr.name))

    arcpy.AddMessage("载入三普工具箱")
    arcpy.ImportToolbox(sanpu_toolbox)

    def to_temp(name):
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
            "单部件": "r_sp",
            "Eliminate预消除": "r_ep",
            "最终输出_坐标转换": "r_pf"
        }
        short_name = short_names.get(name, name[:8])
        return os.path.join(temp_gdb, short_name)

    # 检查栅格坐标系
    desc_raster = arcpy.Describe(qinshi_raster)
    raster_sr = desc_raster.spatialReference
    if raster_sr.name != target_sr.name:
        arcpy.AddMessage("栅格坐标系({})与目标坐标系({})不同，需要转换".format(raster_sr.name, target_sr.name))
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
    arcpy.AddMessage("  重分类后要素数量: {}".format(int(arcpy.GetCount_management(reclassified_qinshi)[0])))

    arcpy.AddMessage("平滑滤波1")
    filter_qinshi1 = to_temp("滤波1")
    filter_qinshi1_out_raster = arcpy.sa.MajorityFilter(
        in_raster=reclassified_qinshi,
        number_neighbors="EIGHT",
        majority_definition="MAJORITY"
    )
    filter_qinshi1_out_raster.save(filter_qinshi1)
    arcpy.AddMessage("  滤波1后要素数量: {}".format(int(arcpy.GetCount_management(filter_qinshi1)[0])))

    arcpy.AddMessage("平滑滤波2")
    filter_qinshi2 = to_temp("滤波2")
    filter_qinshi2_out_raster = arcpy.sa.MajorityFilter(
        in_raster=filter_qinshi1,
        number_neighbors="EIGHT",
        majority_definition="MAJORITY"
    )
    filter_qinshi2_out_raster.save(filter_qinshi2)
    arcpy.AddMessage("  滤波2后要素数量: {}".format(int(arcpy.GetCount_management(filter_qinshi2)[0])))

    arcpy.AddMessage("边界清理1")
    boundary_clean1 = to_temp("边界清理1")
    boundary_clean1_out_raster = arcpy.sa.BoundaryClean(
        in_raster=filter_qinshi2,
        sort_type="NO_SORT",
        number_of_runs="TWO_WAY"
    )
    boundary_clean1_out_raster.save(boundary_clean1)
    arcpy.AddMessage("  边界清理1后要素数量: {}".format(int(arcpy.GetCount_management(boundary_clean1)[0])))

    arcpy.AddMessage("边界清理2")
    boundary_clean2 = to_temp("边界清理2")
    boundary_clean2_out_raster = arcpy.sa.BoundaryClean(
        in_raster=boundary_clean1,
        sort_type="NO_SORT",
        number_of_runs="TWO_WAY"
    )
    boundary_clean2_out_raster.save(boundary_clean2)
    arcpy.AddMessage("  边界清理2后要素数量: {}".format(int(arcpy.GetCount_management(boundary_clean2)[0])))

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
    arcpy.AddMessage("  栅格转面后要素数量: {}".format(int(arcpy.GetCount_management(qinshi_raster_to_polygon)[0])))

    arcpy.AddMessage("小面积图斑消除（多部件转单部件+迭代Eliminate）")

    qinshi_eliminate = to_temp("循环消除")

    # 获取字段列表
    out_desc = arcpy.Describe(qinshi_raster_to_polygon)
    oid_field = out_desc.OIDFieldName

    out_fields = [f.name for f in out_desc.fields
        if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
    search_fields = ["OID@"] + out_fields + ["SHAPE@", "SHAPE@AREA"]

    # 读取所有要素到内存
    arcpy.AddMessage("  读取所有要素到内存...")
    all_data = {}
    with arcpy.da.SearchCursor(qinshi_raster_to_polygon, search_fields) as s_cur:
        for row in s_cur:
            oid = row[0]
            geom = row[-2]
            area = row[-1]
            attrs = list(row[1:-2])
            all_data[oid] = {'attrs': attrs, 'geom': geom, 'area': area}

    arcpy.AddMessage("  共读取 {} 个要素".format(len(all_data)))

    # 先进行多部件转单部件
    arcpy.AddMessage("  多部件转单部件...")
    qinshi_singlepart = to_temp("单部件")
    if arcpy.Exists(qinshi_singlepart):
        arcpy.management.Delete(qinshi_singlepart)
    arcpy.management.MultipartToSinglepart(
        in_features=qinshi_raster_to_polygon,
        out_feature_class=qinshi_singlepart
    )
    arcpy.AddMessage("  多部件转单部件后: {}".format(int(arcpy.GetCount_management(qinshi_singlepart)[0])))

    # 迭代Eliminate消除小面积
    arcpy.AddMessage("  开始迭代Eliminate...")
    iteration = 0

    while iteration < 25:
        iteration += 1

        # 统计当前小面积数量
        small_count = sum(1 for data in all_data.values() if data['area'] < 50000)
        arcpy.AddMessage("  第 {} 次迭代: 小面积图斑 {} 个".format(iteration, small_count))

        if small_count == 0:
            break

        # 构建临时要素类用于Eliminate
        temp_current = to_temp("迭代_{}".format(iteration))
        if arcpy.Exists(temp_current):
            arcpy.management.Delete(temp_current)

        # 写入当前所有要素
        arcpy.management.CreateFeatureclass(
            out_path=temp_gdb,
            out_name=os.path.basename(temp_current),
            geometry_type="POLYGON",
            template=qinshi_singlepart
        )
        arcpy.management.DefineProjection(temp_current, target_sr)

        temp_desc = arcpy.Describe(temp_current)
        temp_fields = [f.name for f in temp_desc.fields
            if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
        insert_fields = temp_fields + ["SHAPE@"]

        with arcpy.da.InsertCursor(temp_current, insert_fields) as i_cur:
            for oid, data in all_data.items():
                attrs = []
                for f_name in temp_fields:
                    val = data['attrs'][out_fields.index(f_name)] if f_name in out_fields else None
                    attrs.append(val if val is not None else 0)
                i_cur.insertRow(attrs + [data['geom']])

        # 选择小面积要素并Eliminate
        layer_name = "layer_eliminate_{}".format(iteration)
        if arcpy.Exists(layer_name):
            arcpy.management.Delete(layer_name)

        arcpy.management.MakeFeatureLayer(temp_current, layer_name)
        arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=layer_name,
            selection_type="NEW_SELECTION",
            where_clause="Shape_Area < 50000"
        )

        eliminate_out = to_temp("Eliminate结果_{}".format(iteration))
        if arcpy.Exists(eliminate_out):
            arcpy.management.Delete(eliminate_out)

        arcpy.management.Eliminate(
            in_features=layer_name,
            out_feature_class=eliminate_out,
            selection="AREA",
            ex_where_clause="",
            ex_features=None
        )

        arcpy.management.Delete(layer_name)
        arcpy.management.Delete(temp_current)

        # 重新读取Eliminate后的数据到内存
        all_data.clear()
        with arcpy.da.SearchCursor(eliminate_out, search_fields) as s_cur:
            for row in s_cur:
                oid = row[0]
                geom = row[-2]
                area = row[-1]
                attrs = list(row[1:-2])
                all_data[oid] = {'attrs': attrs, 'geom': geom, 'area': area}

        arcpy.management.Delete(eliminate_out)

    arcpy.AddMessage("  迭代Eliminate完成，最终 {} 个图斑".format(len(all_data)))

    # 写入结果到qinshi_eliminate
    arcpy.AddMessage("  写入qinshi_eliminate...")
    if arcpy.Exists(qinshi_eliminate):
        arcpy.management.Delete(qinshi_eliminate)
    arcpy.management.CreateFeatureclass(
        out_path=temp_gdb,
        out_name=os.path.basename(qinshi_eliminate),
        geometry_type="POLYGON",
        template=qinshi_singlepart
    )
    arcpy.management.DefineProjection(qinshi_eliminate, target_sr)

    temp_desc = arcpy.Describe(qinshi_eliminate)
    temp_fields = [f.name for f in temp_desc.fields
        if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
    insert_fields = temp_fields + ["SHAPE@"]

    with arcpy.da.InsertCursor(qinshi_eliminate, insert_fields) as i_cur:
        for oid, data in all_data.items():
            attrs = [data['attrs'][out_fields.index(f_name)] if f_name in out_fields else 0 for f_name in temp_fields]
            i_cur.insertRow(attrs + [data['geom']])

    arcpy.AddMessage("  小面积消除后要素数量: {}".format(int(arcpy.GetCount_management(qinshi_eliminate)[0])))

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
        in_features="{};{}".format(target_split_line, split_aim),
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

    arcpy.AddMessage("合并拆分与未拆分单元")
    qinshi_merge_res = to_temp("合并结果")
    if arcpy.Exists(qinshi_merge_res):
        arcpy.management.Delete(qinshi_merge_res)
    arcpy.management.Merge(
        inputs="{};{}".format(qinshi_split_res, not_split_aim),
        output=qinshi_merge_res,
        field_mappings=None,
        add_source="NO_SOURCE_INFO",
        field_match_mode="AUTOMATIC"
    )
    arcpy.AddMessage("  Merge后要素数量: {}".format(int(arcpy.GetCount_management(qinshi_merge_res)[0])))

    arcpy.AddMessage("按原边界裁剪")
    qinshi_unit_res = to_temp("未消除单元结果")
    arcpy.analysis.Clip(
        in_features=qinshi_merge_res,
        clip_features=first_unit,
        out_feature_class=qinshi_unit_res
    )
    arcpy.AddMessage("  Clip后要素数量: {}".format(int(arcpy.GetCount_management(qinshi_unit_res)[0])))

    arcpy.AddMessage("小面积图斑消除（最终结果）")
    out_desc = arcpy.Describe(qinshi_unit_res)
    oid_field = out_desc.OIDFieldName

    out_fields = [f.name for f in out_desc.fields
        if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
    search_fields = ["OID@"] + out_fields + ["SHAPE@", "SHAPE@AREA"]

    arcpy.AddMessage("  读取所有要素到内存...")
    all_data = {}
    with arcpy.da.SearchCursor(qinshi_unit_res, search_fields) as s_cur:
        for row in s_cur:
            oid = row[0]
            geom = row[-2]
            area = row[-1]
            attrs = list(row[1:-2])
            all_data[oid] = {'attrs': attrs, 'geom': geom, 'area': area}

    arcpy.AddMessage("  共读取 {} 个要素".format(len(all_data)))

    # 先进行多部件转单部件
    arcpy.AddMessage("  多部件转单部件...")
    qinshi_singlepart = to_temp("单部件")
    if arcpy.Exists(qinshi_singlepart):
        arcpy.management.Delete(qinshi_singlepart)
    arcpy.management.MultipartToSinglepart(
        in_features=qinshi_unit_res,
        out_feature_class=qinshi_singlepart
    )
    arcpy.AddMessage("  多部件转单部件后: {}".format(int(arcpy.GetCount_management(qinshi_singlepart)[0])))

    # 迭代Eliminate消除小面积
    arcpy.AddMessage("  开始迭代Eliminate...")
    iteration = 0

    while iteration < 25:
        iteration += 1

        # 统计当前小面积数量
        small_count = sum(1 for data in all_data.values() if data['area'] < 5000)
        arcpy.AddMessage("  第 {} 次迭代: 小面积图斑 {} 个".format(iteration, small_count))

        if small_count == 0:
            break

        # 构建临时要素类用于Eliminate
        temp_current = to_temp("迭代_{}".format(iteration))
        if arcpy.Exists(temp_current):
            arcpy.management.Delete(temp_current)

        # 写入当前所有要素
        arcpy.management.CreateFeatureclass(
            out_path=temp_gdb,
            out_name=os.path.basename(temp_current),
            geometry_type="POLYGON",
            template=qinshi_singlepart
        )
        arcpy.management.DefineProjection(temp_current, target_sr)

        temp_desc = arcpy.Describe(temp_current)
        temp_fields = [f.name for f in temp_desc.fields
            if f.type not in ["OID", "Geometry", "GlobalID", "Raster", "Blob"]]
        insert_fields = temp_fields + ["SHAPE@"]

        with arcpy.da.InsertCursor(temp_current, insert_fields) as i_cur:
            for oid, data in all_data.items():
                attrs = []
                for f_name in temp_fields:
                    val = data['attrs'][out_fields.index(f_name)] if f_name in out_fields else None
                    attrs.append(val if val is not None else 0)
                i_cur.insertRow(attrs + [data['geom']])

        # 选择小面积要素并Eliminate
        layer_name = "layer_eliminate_{}".format(iteration)
        if arcpy.Exists(layer_name):
            arcpy.management.Delete(layer_name)

        arcpy.management.MakeFeatureLayer(temp_current, layer_name)
        arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=layer_name,
            selection_type="NEW_SELECTION",
            where_clause="Shape_Area < 5000"
        )

        eliminate_out = to_temp("Eliminate结果_{}".format(iteration))
        if arcpy.Exists(eliminate_out):
            arcpy.management.Delete(eliminate_out)

        arcpy.management.Eliminate(
            in_features=layer_name,
            out_feature_class=eliminate_out,
            selection="AREA",
            ex_where_clause="",
            ex_features=None
        )

        arcpy.management.Delete(layer_name)
        arcpy.management.Delete(temp_current)

        # 重新读取Eliminate后的数据到内存
        all_data.clear()
        with arcpy.da.SearchCursor(eliminate_out, search_fields) as s_cur:
            for row in s_cur:
                oid = row[0]
                geom = row[-2]
                area = row[-1]
                attrs = list(row[1:-2])
                all_data[oid] = {'attrs': attrs, 'geom': geom, 'area': area}

        arcpy.management.Delete(eliminate_out)

    arcpy.AddMessage("  迭代Eliminate完成，最终 {} 个图斑".format(len(all_data)))

    arcpy.AddMessage("  写入最终结果...")
    if arcpy.Exists(output_unit):
        arcpy.management.Delete(output_unit)
    arcpy.management.CreateFeatureclass(
        out_path=os.path.dirname(output_unit),
        out_name=os.path.basename(output_unit),
        geometry_type="POLYGON",
        template=qinshi_unit_res
    )
    arcpy.management.DefineProjection(output_unit, target_sr)

    insert_fields = out_fields + ["SHAPE@"]
    with arcpy.da.InsertCursor(output_unit, insert_fields) as i_cur:
        for oid, data in all_data.items():
            attrs = [v if v is not None else 0 for v in data['attrs']]
            i_cur.insertRow(attrs + [data['geom']])

    arcpy.AddMessage("  最终输出要素数量: {}".format(int(arcpy.GetCount_management(output_unit)[0])))

    desc_output = arcpy.Describe(output_unit)
    output_sr = desc_output.spatialReference
    if output_sr.name != target_sr.name:
        arcpy.AddMessage("最终输出坐标系需要转换")
        output_unit_temp = to_temp("最终输出_坐标转换")
        arcpy.management.Project(
            in_dataset=output_unit,
            out_dataset=output_unit_temp,
            out_coor_system=target_sr
        )
        arcpy.management.CopyFeatures(output_unit_temp, output_unit)

    arcpy.AddMessage("评价单元拆分完成")
