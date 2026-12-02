<script setup lang="ts">
	import { reactive, onMounted, watch } from 'vue';
	import { useRoute } from 'vue-router';
	import { useHelpers } from '@/helpers';
	import WaterAllocationForm from './WaterAllocationForm.vue';

	const route = useRoute();
	const { api, currentProject, errors, utilities } = useHelpers();

	let data:any = reactive({
		paths: {
			data: 'water_rights/allocation'
		},
		page: {
			loading: false,
			error: null
		},
		item: {}
	});

	async function get() {
		if (route.params.id === undefined) return;
		data.page.loading = true;
		data.page.error = null;

		try {
			const response = await api.get(`${data.paths.data}/${route.params.id}`, currentProject.getApiHeader());
			errors.log(response.data);
			data.item = response.data;
		} catch (error) {
			data.page.error = errors.logError(error, 'Unable to get project information from database.');
		}
			
		data.page.loading = false;
	}

	onMounted(async () => await get())
	watch(() => route.path, async () => await get())
</script>

<template>
	<project-container :loading="data.page.loading" :load-error="data.page.error">
		<file-header input-file="place_of_use.wro" docs-path="water-allocation" use-io>
			<router-link to="/edit/water-rights/allocation">Water Allocation</router-link>
			/ Edit
		</file-header>

		<v-alert type="info" variant="tonal" class="mb-4">
			These earlier project settings are saved for reference. Provide the new files in Run → Input Files.
		</v-alert>
		<water-allocation-form is-update :item="data.item"></water-allocation-form>
	</project-container>
</template>
