<template>
    <el-upload class="upload-demo" drag :limit="1" :auto-upload="false" accept=".pdb"
        :on-remove="handleRemove" ref="upload" :on-exceed="handleExceed"
        :on-change="handleFileChange" v-model:file-list="fileList">
        <el-icon color="#8A2BE2"><upload-filled /></el-icon>
        <br>
        <el-text>Drop file here or</el-text><el-text class="mx-1" color="#8A2BE2"><em>click to
                upload</em></el-text>
    </el-upload>
</template>

<script lang="ts" setup>
// 接收父组件传递的文件类型
defineProps<{
    FileType: string;
}>();

import { ref } from 'vue';
import { ElMessage } from 'element-plus';
import type { UploadInstance, UploadProps, UploadRawFile, UploadUserFile } from 'element-plus';

const upload = ref<UploadInstance | null>(null);
const fileList = ref<UploadUserFile[]>([]);

// 定义 emit
const emit = defineEmits(['fileChange']);

// 文件变化时，发送事件通知父组件
const handleFileChange: UploadProps['onChange'] = (file) => {
    if (file.size && file.size / 1024 / 1024 > 10) {
        ElMessage.error('PDB files cannot be larger than 10MB!');
        fileList.value = [];
        emit('fileChange', null);
        return;
    }
    emit('fileChange', '1');
};

// 文件移除时，清除文件状态
const handleRemove = () => {
    emit('fileChange', null);
};

// 处理文件超出限制的情况：只替换文件，不自动上传
const handleExceed: UploadProps['onExceed'] = (files) => {
    upload.value?.clearFiles();
    const nextFile = files[0] as UploadRawFile;
    upload.value?.handleStart(nextFile);
};

// 示例文件
const initialFileList: UploadUserFile[] = [
    {
        name: '6RKF_A.pdb',
        url: ''
    }
];

// 使用示例
const fillInput = () => {
    fileList.value = [...initialFileList];
};

// 真实上传的文件（示例文件没有 raw）
const getFile = (): UploadRawFile | null => {
    return fileList.value[0]?.raw ?? null;
};

// 当前选中的是不是示例文件
const isSample = (): boolean => {
    const first = fileList.value[0];
    return first !== undefined && !first.raw;
};

defineExpose({
    getFile,
    isSample,
    fillInput
});
</script>

<style scoped>
:deep(.ep-upload .ep-upload-dragger) {
    padding-top: 12px;
    height: 70px;
}

:deep(.ep-upload-list) {
    margin-bottom: 10px !important;
}
</style>
