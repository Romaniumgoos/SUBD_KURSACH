import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

# Создадим красивую, чистую ациклическую схему реляционной БД в diagram_db_schema.drawio
# В соответствии с канонической ациклической архитектурой:
# 1. users -> patients (1:1)
# 2. users -> doctors (1:1)
# 3. users -> lab_technicians (1:1)
# 4. patients + doctors -> appointments (M:N прием врача - ЕДИНСТВЕННЫЙ путь между patients и doctors)
# 5. patients + lab_test_catalog + lab_technicians -> lab_results (звезда без циклов)
# 6. patients + medical_thresholds -> iot_logs -> alerts (строгая линейная цепочка телеметрии без циклов)

def generate_acyclic_db_schema():
    xml_content = '''<mxfile host="app.diagrams.net" agent="Mozilla/5.0">
  <diagram id="er-pgadmin-layout" name="Рисунок 2.9 — ER-схема БД (Ациклическая)">
    <mxGraphModel dx="1800" dy="1300" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1800" pageHeight="1300" math="0" shadow="0">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />

        <!-- ================= HEADER BANNER ================= -->
        <mxCell id="banner" value="&lt;b&gt;РЕЛЯЦИОННАЯ СХЕМА БАЗЫ ДАННЫХ (АЦИКЛИЧЕСКАЯ СТРУКТУРА)&lt;/b&gt;&lt;br&gt;&lt;font style=&quot;font-size: 11px; font-weight: normal;&quot;&gt;Устранены паразитные замкнутые контуры (циклы) между Пациентом, Врачом, Порогами и Тревогами. Модель строго нормализована (3NF).&lt;/font&gt;" style="rounded=1;whiteSpace=wrap;html=1;fillColor=#f8f9fa;strokeColor=#495057;strokeWidth=1.5;fontSize=14;fontColor=#212529;align=center;" vertex="1" parent="1">
          <mxGeometry x="50" y="20" width="1600" height="50" as="geometry" />
        </mxCell>

        <!-- ================= 1. SUPERCLASS: USERS ================= -->
        <mxCell id="tbl-users" value="users (Пользователи системы)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#dae8fc;strokeColor=#6c8ebf;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="700" y="100" width="260" height="182" as="geometry" />
        </mxCell>
        <mxCell id="usr-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-users">
          <mxGeometry y="28" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="usr-2" value="username : varchar(50) [UNIQUE]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-users">
          <mxGeometry y="50" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="usr-3" value="password_hash : varchar(255)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-users">
          <mxGeometry y="72" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="usr-4" value="email : varchar(100)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-users">
          <mxGeometry y="94" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="usr-5" value="phone : varchar(20)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-users">
          <mxGeometry y="116" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="usr-6" value="role : user_role" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-users">
          <mxGeometry y="138" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="usr-7" value="created_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-users">
          <mxGeometry y="160" width="260" height="22" as="geometry" />
        </mxCell>

        <!-- ================= 2. ROLE PROFILES: PATIENTS, DOCTORS, LABTECH ================= -->
        <!-- PATIENTS -->
        <mxCell id="tbl-patients" value="patients (Пациенты)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#d5e8d4;strokeColor=#82b366;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="360" y="340" width="260" height="204" as="geometry" />
        </mxCell>
        <mxCell id="pat-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-patients">
          <mxGeometry y="28" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-2" value="user_id : integer [FK -&gt; users.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-patients">
          <mxGeometry y="50" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-3" value="card_number : varchar(32) [UNIQUE]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-patients">
          <mxGeometry y="72" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-4" value="first_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-patients">
          <mxGeometry y="94" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-5" value="last_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-patients">
          <mxGeometry y="116" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-6" value="middle_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-patients">
          <mxGeometry y="138" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-7" value="birth_date : date" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-patients">
          <mxGeometry y="160" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="pat-8" value="address : text" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-patients">
          <mxGeometry y="182" width="260" height="22" as="geometry" />
        </mxCell>

        <!-- DOCTORS -->
        <mxCell id="tbl-doctors" value="doctors (Врачи)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#d5e8d4;strokeColor=#82b366;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="720" y="340" width="260" height="182" as="geometry" />
        </mxCell>
        <mxCell id="doc-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="28" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="doc-2" value="user_id : integer [FK -&gt; users.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="50" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="doc-3" value="first_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="72" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="doc-4" value="last_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="94" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="doc-5" value="specialization : varchar(120)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="116" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="doc-6" value="license_number : varchar(64)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="138" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="doc-7" value="hire_date : date" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-doctors">
          <mxGeometry y="160" width="260" height="22" as="geometry" />
        </mxCell>

        <!-- LAB TECHNICIANS -->
        <mxCell id="tbl-labtech" value="lab_technicians (Сотрудники лаб.)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#d5e8d4;strokeColor=#82b366;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="1080" y="340" width="260" height="160" as="geometry" />
        </mxCell>
        <mxCell id="lt-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-labtech">
          <mxGeometry y="28" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lt-2" value="user_id : integer [FK -&gt; users.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-labtech">
          <mxGeometry y="50" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lt-3" value="first_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-labtech">
          <mxGeometry y="72" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lt-4" value="last_name : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-labtech">
          <mxGeometry y="94" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lt-5" value="position : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-labtech">
          <mxGeometry y="116" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lt-6" value="hire_date : date" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-labtech">
          <mxGeometry y="138" width="260" height="22" as="geometry" />
        </mxCell>

        <!-- ================= 3. APPOINTMENTS (ЕДИНСТВЕННАЯ СВЯЗЬ ВРАЧ-ПАЦИЕНТ) ================= -->
        <mxCell id="tbl-appointments" value="appointments (Приёмы / Записи)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#ffe6cc;strokeColor=#d79b00;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="540" y="600" width="270" height="160" as="geometry" />
        </mxCell>
        <mxCell id="ap-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-appointments">
          <mxGeometry y="28" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="ap-2" value="patient_id : integer [FK -&gt; patients.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-appointments">
          <mxGeometry y="50" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="ap-3" value="doctor_id : integer [FK -&gt; doctors.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-appointments">
          <mxGeometry y="72" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="ap-4" value="appointment_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-appointments">
          <mxGeometry y="94" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="ap-5" value="status : appointment_status" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-appointments">
          <mxGeometry y="116" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="ap-6" value="notes : text" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-appointments">
          <mxGeometry y="138" width="270" height="22" as="geometry" />
        </mxCell>

        <!-- ================= 4. LAB TESTS SUBSYSTEM (CATALOG & RESULTS) ================= -->
        <!-- CATALOG -->
        <mxCell id="tbl-catalog" value="lab_test_catalog (Справочник анализов)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#fff2cc;strokeColor=#d6b656;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="1260" y="600" width="270" height="160" as="geometry" />
        </mxCell>
        <mxCell id="cat-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-catalog">
          <mxGeometry y="28" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="cat-2" value="test_code : varchar(32) [UNIQUE]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-catalog">
          <mxGeometry y="50" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="cat-3" value="test_name : varchar(150)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-catalog">
          <mxGeometry y="72" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="cat-4" value="category : varchar(50)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-catalog">
          <mxGeometry y="94" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="cat-5" value="unit : varchar(16)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-catalog">
          <mxGeometry y="116" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="cat-6" value="reference_range : varchar(100)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-catalog">
          <mxGeometry y="138" width="270" height="22" as="geometry" />
        </mxCell>

        <!-- LAB RESULTS -->
        <mxCell id="tbl-lab-results" value="lab_results (Результаты анализов)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#ffe6cc;strokeColor=#d79b00;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="960" y="600" width="270" height="226" as="geometry" />
        </mxCell>
        <mxCell id="lr-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="28" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-2" value="patient_id : integer [FK -&gt; patients.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="50" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-3" value="test_id : integer [FK -&gt; catalog.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="72" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-4" value="uploaded_by : integer [FK -&gt; labtech.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="94" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-5" value="value_numeric : double precision" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="116" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-6" value="value_text : varchar(255)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="138" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-7" value="status : lab_result_status" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="160" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-8" value="measured_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="182" width="270" height="22" as="geometry" />
        </mxCell>
        <mxCell id="lr-9" value="published_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-lab-results">
          <mxGeometry y="204" width="270" height="22" as="geometry" />
        </mxCell>

        <!-- ================= 5. IoT & TELEMETRY SUBSYSTEM (СТРОГО ЛИНЕЙНАЯ ВЕТКА) ================= -->
        <!-- THRESHOLDS: Клинический справочник норм показателей (без циклов к пациенту и врачу) -->
        <mxCell id="tbl-thr" value="medical_thresholds (Справочник норм)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#fff2cc;strokeColor=#d6b656;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="60" y="600" width="250" height="160" as="geometry" />
        </mxCell>
        <mxCell id="th-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-thr">
          <mxGeometry y="28" width="250" height="22" as="geometry" />
        </mxCell>
        <mxCell id="th-2" value="metric_code : varchar(32) [UNIQUE]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-thr">
          <mxGeometry y="50" width="250" height="22" as="geometry" />
        </mxCell>
        <mxCell id="th-3" value="parameter_name : varchar(100)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-thr">
          <mxGeometry y="72" width="250" height="22" as="geometry" />
        </mxCell>
        <mxCell id="th-4" value="min_normal : double precision" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-thr">
          <mxGeometry y="94" width="250" height="22" as="geometry" />
        </mxCell>
        <mxCell id="th-5" value="max_normal : double precision" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-thr">
          <mxGeometry y="116" width="250" height="22" as="geometry" />
        </mxCell>
        <mxCell id="th-6" value="critical_delta : double precision" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-thr">
          <mxGeometry y="138" width="250" height="22" as="geometry" />
        </mxCell>

        <!-- IOT LOGS: телеметрия пациента -->
        <mxCell id="tbl-iot" value="iot_logs (Показания телеметрии)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#f8cecc;strokeColor=#b85450;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="240" y="820" width="260" height="182" as="geometry" />
        </mxCell>
        <mxCell id="iot-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-iot">
          <mxGeometry y="28" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="iot-2" value="patient_id : integer [FK -&gt; patients.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-iot">
          <mxGeometry y="50" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="iot-3" value="device_id : varchar(64)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-iot">
          <mxGeometry y="72" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="iot-4" value="pulse_bpm : smallint" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-iot">
          <mxGeometry y="94" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="iot-5" value="spo2_percent : smallint" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-iot">
          <mxGeometry y="116" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="iot-6" value="recorded_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-iot">
          <mxGeometry y="138" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="iot-7" value="received_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-iot">
          <mxGeometry y="160" width="260" height="22" as="geometry" />
        </mxCell>

        <!-- ALERTS: оповещения, порождаемые аномалией конкретного лога телеметрии -->
        <mxCell id="tbl-alerts" value="alerts (Критические оповещения)" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=28;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;fillColor=#f8cecc;strokeColor=#b85450;fontColor=#000000;strokeWidth=2;fontSize=12;" vertex="1" parent="1">
          <mxGeometry x="240" y="1060" width="260" height="182" as="geometry" />
        </mxCell>
        <mxCell id="al-1" value="id : serial [PK]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=5;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="28" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="al-2" value="iot_log_id : integer [FK -&gt; iot_logs.id]" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;fontStyle=1;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="50" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="al-3" value="level : alert_level" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="72" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="al-4" value="message : text" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="94" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="al-5" value="metric_code : varchar(32)" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="116" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="al-6" value="status : alert_status" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="138" width="260" height="22" as="geometry" />
        </mxCell>
        <mxCell id="al-7" value="created_at : timestamp" style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=8;fontSize=11;" vertex="1" parent="tbl-alerts">
          <mxGeometry y="160" width="260" height="22" as="geometry" />
        </mxCell>

        <!-- ================= EDGES (СТРОГО АЦИКЛИЧЕСКИЕ СВЯЗИ) ================= -->
        <!-- Users -> Patients (1:1) -->
        <mxCell id="e-usr-pat" value="1 : 1" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#4a90e2;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.25;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-users" target="tbl-patients">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Users -> Doctors (1:1) -->
        <mxCell id="e-usr-doc" value="1 : 1" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#4a90e2;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-users" target="tbl-doctors">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Users -> LabTech (1:1) -->
        <mxCell id="e-usr-lt" value="1 : 1" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#4a90e2;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.85;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-users" target="tbl-labtech">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Patients -> Appointments (1:N) -->
        <mxCell id="e-pat-app" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#2b7b39;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.7;exitY=1;exitDx=0;exitDy=0;entryX=0.3;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-patients" target="tbl-appointments">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Doctors -> Appointments (1:N) -->
        <mxCell id="e-doc-app" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#2b7b39;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.3;exitY=1;exitDx=0;exitDy=0;entryX=0.7;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-doctors" target="tbl-appointments">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Patients -> Lab Results (1:N) -->
        <mxCell id="e-pat-lr" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#82b366;strokeWidth=1.8;fontSize=11;fontStyle=1;exitX=1;exitY=0.6;exitDx=0;exitDy=0;entryX=0;entryY=0.3;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-patients" target="tbl-lab-results">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Catalog -> Lab Results (1:N) -->
        <mxCell id="e-cat-lr" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#d6b656;strokeWidth=1.8;fontSize=11;fontStyle=1;exitX=0;exitY=0.5;exitDx=0;exitDy=0;entryX=1;entryY=0.5;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-catalog" target="tbl-lab-results">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- LabTech -> Lab Results (1:N) -->
        <mxCell id="e-lt-lr" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#82b366;strokeWidth=1.8;fontSize=11;fontStyle=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.6;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-labtech" target="tbl-lab-results">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Patients -> IoT Logs (1:N) -->
        <mxCell id="e-pat-iot" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#b85450;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.3;exitY=1;exitDx=0;exitDy=0;entryX=0.6;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-patients" target="tbl-iot">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- Thresholds -> IoT Logs (1:N нормирование) -->
        <mxCell id="e-thr-iot" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#d6b656;strokeWidth=1.8;fontSize=11;fontStyle=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.15;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-thr" target="tbl-iot">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

        <!-- IoT Logs -> Alerts (1:N генерация алертов при выходе за нормы) -->
        <mxCell id="e-iot-alt" value="1 : N" style="edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;strokeColor=#b85450;strokeWidth=2;fontSize=11;fontStyle=1;exitX=0.5;exitY=1;exitDx=0;exitDy=0;entryX=0.5;entryY=0;entryDx=0;entryDy=0;" edge="1" parent="1" source="tbl-iot" target="tbl-alerts">
          <mxGeometry relative="1" as="geometry" />
        </mxCell>

      </root>
    </mxGraphModel>
  </diagram>
</mxfile>'''
    with open('diagram_db_schema.drawio', 'w', encoding='utf-8') as f:
        f.write(xml_content)
    print("diagram_db_schema.drawio successfully updated with acyclic schema!")

generate_acyclic_db_schema()
